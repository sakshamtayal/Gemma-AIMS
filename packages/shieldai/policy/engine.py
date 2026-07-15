"""Policy engine — loads JSON policy packs, evaluates deny-by-default rules.

Policy packs define: allowed jurisdictions, allowed tool actions, required
disclaimers, scope boundaries, and escalation triggers.  The engine loads
them from JSON and evaluates each rule against a Case context.
"""

import json
import os
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field

from packages.domain import Case
from packages.shieldai.errors import (
    PolicyError, ToolAuthorityError, JurisdictionMismatchError,
    ScopeViolationError,
)


@dataclass(frozen=True)
class PolicyRule:
    """A single rule from a policy pack."""
    name: str
    type: str                # 'deny', 'allow', 'require', 'warn'
    condition: Dict[str, Any]  # JSON condition tree
    message: str


@dataclass(frozen=True)
class PolicyPack:
    """A loaded policy pack for a specific jurisdiction/domain."""
    name: str
    version: str
    jurisdiction: str
    rules: List[PolicyRule]
    disclaimer_template: str = ""
    escalation_keywords: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class PolicyVerdict:
    """Result of evaluating a policy pack against a Case context."""
    allowed: bool
    denied_rules: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    escalation_recommended: bool = False


class PolicyEngine:
    """Loads policy JSON and evaluates rules against Case context."""

    def __init__(self, packs_dir: Optional[str] = None):
        if packs_dir is None:
            packs_dir = os.path.join(os.path.dirname(__file__), "packs")
        self._packs_dir = packs_dir
        self._packs: Dict[str, PolicyPack] = {}
        self._load_all()

    def _load_all(self) -> None:
        """Load all .json policy packs from the packs directory."""
        if not os.path.isdir(self._packs_dir):
            return
        for filename in sorted(os.listdir(self._packs_dir)):
            if filename.endswith(".json"):
                path = os.path.join(self._packs_dir, filename)
                try:
                    self._load_pack(path)
                except (json.JSONDecodeError, KeyError) as e:
                    # Skip malformed packs — don't crash the engine
                    pass

    def _load_pack(self, path: str) -> None:
        with open(path) as f:
            data = json.load(f)
        name = data.get("name", os.path.basename(path))
        rules = [
            PolicyRule(
                name=r["name"], type=r["type"],
                condition=r.get("condition", {}), message=r.get("message", ""),
            )
            for r in data.get("rules", [])
        ]
        pack = PolicyPack(
            name=name,
            version=data.get("version", "1.0"),
            jurisdiction=data.get("jurisdiction", "IN"),
            rules=rules,
            disclaimer_template=data.get("disclaimer_template", ""),
            escalation_keywords=data.get("escalation_keywords", []),
        )
        self._packs[name] = pack

    def get_pack(self, name: str = "default") -> PolicyPack:
        """Return a loaded policy pack by name."""
        if name not in self._packs:
            raise PolicyError(f"Policy pack '{name}' not found")
        return self._packs[name]

    def evaluate(self, case: Case, pack_name: str = "default",
                 action: str = "", tool_name: str = "") -> PolicyVerdict:
        """Evaluate all rules in a policy pack against a Case.

        Args:
            case: The Case context
            pack_name: Which policy pack to use
            action: The action being attempted (e.g. 'draft_legal_notice')
            tool_name: The tool being invoked (e.g. 'citation_lookup')

        Returns:
            PolicyVerdict with allow/deny decision
        """
        pack = self.get_pack(pack_name)
        denied = []
        warnings = []

        # Jurisdiction check
        if pack.jurisdiction not in ("*", case.jurisdiction.value):
            denied.append(f"Jurisdiction mismatch: case={case.jurisdiction.value}, policy={pack.jurisdiction}")

        for rule in pack.rules:
            result = self._evaluate_rule(rule, case, action, tool_name)
            if rule.type == "deny" and result:
                denied.append(rule.message or rule.name)
            elif rule.type == "warn" and result:
                warnings.append(rule.message or rule.name)

        escalation = any(
            kw.lower() in action.lower()
            for kw in pack.escalation_keywords
        )

        return PolicyVerdict(
            allowed=len(denied) == 0,
            denied_rules=denied,
            warnings=warnings,
            escalation_recommended=escalation,
        )

    def _evaluate_rule(self, rule: PolicyRule, case: Case,
                       action: str, tool_name: str) -> bool:
        """Evaluate whether a single rule's condition matches.

        Returns True if the condition matches (rule should fire).
        """
        cond = rule.condition
        if not cond:
            return True  # Empty condition = always fire (deny-by-default)

        op = cond.get("op", "equals")
        field = cond.get("field", "")
        value = cond.get("value", "")

        # Resolve field from case
        actual = self._resolve_field(case, field, action, tool_name)
        if actual is None:
            return False

        if op == "equals":
            return str(actual).lower() == str(value).lower()
        elif op == "not_equals":
            return str(actual).lower() != str(value).lower()
        elif op == "contains":
            return str(value).lower() in str(actual).lower()
        elif op == "in":
            allowed = [v.strip() for v in str(value).split(",")]
            return str(actual) not in allowed
        elif op == "not_in":
            forbidden = [v.strip() for v in str(value).split(",")]
            return str(actual) in forbidden
        return False

    @staticmethod
    def _resolve_field(case: Case, field: str, action: str,
                       tool_name: str) -> Optional[str]:
        if field == "jurisdiction":
            return case.jurisdiction.value
        elif field == "language":
            return case.language
        elif field == "state":
            return case.state.value
        elif field == "action":
            return action
        elif field == "tool":
            return tool_name
        return None

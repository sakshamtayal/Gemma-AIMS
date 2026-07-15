"""Value-object ↔ JSON translators for the NyayaBot database layer.

Handles recursive serialization of nested MappingProxyType values and
domain value objects (Provenance, ConsentGrant, AuthorityAnchor, etc.)
to/from JSON strings for SQLite TEXT columns.
"""

import json
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Any, Dict, Mapping

from packages.domain.immutability import freeze_mapping, freeze_value


# ── MappingProxyType serialization ────────────────────────────────────────────

def serialize_frozen_mapping(mapping: Mapping[str, Any]) -> str:
    """Serialize a Mapping (including MappingProxyType) to JSON.

    Recursively converts nested MappingProxyType values to plain dicts
    before serialization.  Handles datetime objects and enums via str().
    """
    plain = _to_json_safe(mapping)
    return json.dumps(plain, ensure_ascii=False)


def deserialize_frozen_mapping(json_str: str) -> Mapping[str, Any]:
    """Deserialize JSON to a recursively frozen MappingProxyType.

    The result is wrapped in freeze_mapping() so nested values are
    immutable — matching the domain's immutability contract.
    """
    if not json_str or not json_str.strip():
        return freeze_mapping({})
    plain = json.loads(json_str)
    return freeze_mapping(plain)


def _to_json_safe(obj: Any) -> Any:
    """Recursively convert to JSON-safe types.

    MappingProxyType → dict (recursive)
    frozenset → list (JSON doesn't support sets)
    datetime → ISO-8601 string
    Enum → str value
    tuple → list (JSON arrays)
    """
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, datetime):
        return obj.isoformat()
    if hasattr(obj, 'value') and hasattr(obj, 'name'):
        # Enum-like objects
        return obj.value if isinstance(obj.value, str) else str(obj.value)
    if isinstance(obj, (MappingProxyType, dict, Mapping)):
        return {str(k): _to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (frozenset,)):
        return [_to_json_safe(item) for item in obj]
    if isinstance(obj, (tuple, list)):
        return [_to_json_safe(item) for item in obj]
    return str(obj)


# ── Domain value-object serializers ───────────────────────────────────────────

def serialize_provenance(provenance) -> str:
    """Provenance → JSON for storage in TEXT column."""
    return json.dumps({
        "source_type": provenance.source_type.value,
        "source_id": provenance.source_id,
        "timestamp": provenance.timestamp.isoformat(),
    }, ensure_ascii=False)


def deserialize_provenance(json_str: str):
    """JSON → Provenance value object."""
    from packages.domain import Provenance, ProvenanceSourceType
    if not json_str or not json_str.strip():
        raise ValueError("Cannot deserialize empty provenance JSON")
    data = json.loads(json_str)
    return Provenance(
        source_type=ProvenanceSourceType(data["source_type"]),
        source_id=data["source_id"],
        timestamp=datetime.fromisoformat(data["timestamp"]),
    )


def serialize_consent_grant(consent) -> str:
    """ConsentGrant → JSON for storage in TEXT column."""
    return json.dumps({
        "purpose": consent.purpose,
        "permitted_data_classes": sorted(consent.permitted_data_classes),
        "destination": consent.destination,
        "expiry": consent.expiry.isoformat(),
        "revoked": consent.revoked,
    }, ensure_ascii=False)


def deserialize_consent_grant(json_str: str):
    """JSON → ConsentGrant value object."""
    from packages.domain import ConsentGrant
    if not json_str or not json_str.strip():
        raise ValueError("Cannot deserialize empty consent grant JSON")
    data = json.loads(json_str)
    return ConsentGrant(
        purpose=data["purpose"],
        permitted_data_classes=frozenset(data["permitted_data_classes"]),
        destination=data["destination"],
        expiry=datetime.fromisoformat(data["expiry"]),
        revoked=data.get("revoked", False),
    )


def serialize_authority_anchor(anchor) -> str:
    """AuthorityAnchor → JSON for storage in TEXT column."""
    return json.dumps({
        "source_collection": anchor.source_collection,
        "version_id": anchor.version_id,
        "section": anchor.section,
        "paragraph": anchor.paragraph,
        "page": anchor.page,
    }, ensure_ascii=False)


def deserialize_authority_anchor(json_str: str):
    """JSON → AuthorityAnchor value object."""
    from packages.domain import AuthorityAnchor
    if not json_str or not json_str.strip():
        return None
    data = json.loads(json_str)
    return AuthorityAnchor(
        source_collection=data["source_collection"],
        version_id=data["version_id"],
        section=data["section"],
        paragraph=data.get("paragraph"),
        page=data.get("page"),
    )


def serialize_version_bundle(version_bundle) -> str:
    """VersionBundle → JSON for storage in TEXT column."""
    return json.dumps({
        "application": version_bundle.application,
        "workflow": version_bundle.workflow,
        "policy": version_bundle.policy,
        "model": version_bundle.model,
        "corpus": version_bundle.corpus,
        "template": version_bundle.template,
        "verifier": version_bundle.verifier,
    }, ensure_ascii=False)


def deserialize_version_bundle(json_str: str):
    """JSON → VersionBundle value object."""
    from packages.domain import VersionBundle
    if not json_str or not json_str.strip():
        raise ValueError("Cannot deserialize empty version bundle JSON")
    data = json.loads(json_str)
    return VersionBundle(
        application=data["application"],
        workflow=data["workflow"],
        policy=data["policy"],
        model=data["model"],
        corpus=data["corpus"],
        template=data["template"],
        verifier=data["verifier"],
    )


def serialize_delegation_grant(grant) -> str:
    """DelegationGrant → JSON for storage in TEXT column."""
    return json.dumps({
        "grant_id": grant.grant_id,
        "delegatee_id": grant.delegatee_id,
        "delegated_by_owner": grant.delegated_by_owner,
        "scope": grant.scope,
        "granted_at": grant.granted_at.isoformat(),
        "expires_at": grant.expires_at.isoformat() if grant.expires_at else None,
        "revoked": grant.revoked,
    }, ensure_ascii=False)


def deserialize_delegation_grant(json_str: str):
    """JSON → DelegationGrant value object."""
    from packages.domain import DelegationGrant
    if not json_str or not json_str.strip():
        raise ValueError("Cannot deserialize empty delegation grant JSON")
    data = json.loads(json_str)
    expires_at = None
    if data.get("expires_at"):
        expires_at = datetime.fromisoformat(data["expires_at"])
    return DelegationGrant(
        grant_id=data["grant_id"],
        delegatee_id=data["delegatee_id"],
        delegated_by_owner=data["delegated_by_owner"],
        scope=data["scope"],
        granted_at=datetime.fromisoformat(data["granted_at"]),
        expires_at=expires_at,
        revoked=data.get("revoked", False),
    )

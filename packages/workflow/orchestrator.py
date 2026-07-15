import asyncio
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Callable
import sqlite3

from packages.domain import Case, AuditEvent, Fact, Draft
from packages.domain.value_objects import VersionBundle, Actor
from packages.domain.lifecycle import CaseState
from packages.database.interfaces import CaseRepository
from packages.database.transaction import UnitOfWork
from packages.shieldai import InputGuard, IntermediateGuard, OutputGuard
from packages.shieldai._types import VerificationContext
from packages.ai import InferenceEngine, PromptBuilder
from packages.workflow.config import WorkflowConfig
from packages.workflow.errors import (
    WorkflowException,
    MaxStepsExceededError,
    RunawayLoopError,
    StateMachineError,
    ToolExecutionError
)
from packages.workflow.state_machine import SessionState, WorkflowStateMachine
from packages.workflow.loop_detector import AgentAction, LoopDetector
from packages.workflow.tool_registry import ToolRegistry, ToolResult


class AgentResponse:
    """The outcome of orchestrating a Case ReAct loop session."""

    def __init__(
        self,
        case_id: str,
        status: str,
        final_output: str,
        steps_taken: int,
        history: List[AgentAction],
        errors: List[str] = None
    ) -> None:
        self.case_id = case_id
        self.status = status
        self.final_output = final_output
        self.steps_taken = steps_taken
        self.history = history
        self.errors = errors or []

    def __repr__(self) -> str:
        return (
            f"AgentResponse(case_id={self.case_id!r}, status={self.status!r}, "
            f"final_output={self.final_output!r}, steps_taken={self.steps_taken!r}, "
            f"history_len={len(self.history)}, errors={self.errors})"
        )


class Orchestrator:
    """The central orchestrator running the ReAct loop and coordinating state transitions."""

    def __init__(
        self,
        case_repo: CaseRepository,
        conn: sqlite3.Connection,
        engine: InferenceEngine,
        prompt_builder: PromptBuilder,
        input_guard: InputGuard,
        intermediate_guard: IntermediateGuard,
        output_guard: OutputGuard,
        tool_registry: ToolRegistry,
        config: Optional[WorkflowConfig] = None,
        versions: Optional[VersionBundle] = None,
        clock: Optional[Callable[[], datetime]] = None,
    ) -> None:
        self.case_repo = case_repo
        self._conn = conn
        self.engine = engine
        self.prompt_builder = prompt_builder
        self.input_guard = input_guard
        self.intermediate_guard = intermediate_guard
        self.output_guard = output_guard
        self.tool_registry = tool_registry
        self.config = config or WorkflowConfig()
        self._clock = clock or (lambda: datetime.now(timezone.utc))

        self.versions = versions or VersionBundle(
            application="1.0.0", workflow="1.0.0", policy="1.0.0",
            model="1.0.0", corpus="1.0.0", template="1.0.0", verifier="1.0.0",
        )

        from packages.workflow.planner import WorkflowPlanner
        self.planner = WorkflowPlanner(engine, prompt_builder)
        self.loop_detector = LoopDetector(limit=self.config.loop_detection_window)

    @staticmethod
    def _audit_id(correlation_id: str, step: int, action_name: str) -> str:
        """Deterministic audit event ID from replayable inputs (BF-3)."""
        return f"audit-{correlation_id}-{step}-{action_name}"

    async def process(
        self,
        case_id: str,
        user_input: str,
        actor: Actor,
        correlation_id: str,
        idempotency_key: str,
    ) -> AgentResponse:
        case = self.case_repo.get(case_id)
        if not case:
            return AgentResponse(
                case_id=case_id, status="failed", final_output="",
                steps_taken=0, history=[],
                errors=[f"Case '{case_id}' not found."],
            )

        history: List[AgentAction] = []
        errors: List[str] = []
        steps_taken = 0
        final_output = ""

        # 2. InputGuard validation
        if self.config.input_guard_enabled:
            input_verdict = self.input_guard.verify(user_input)
            if not input_verdict.allowed:
                errors.append(f"Input safety violation: {input_verdict.blocked_reason}")
                try:
                    self._execute_transactional(
                        case,
                        action_name="escalate_safety",
                        actor_id=actor.actor_id,
                        next_state=CaseState.ESCALATED,
                        correlation_id=correlation_id,
                        idempotency_key=f"{idempotency_key}-inputguard-fail",
                        step=0,
                    )
                except Exception as e:
                    errors.append(f"State escalation commit failed: {str(e)}")
                return AgentResponse(
                    case_id=case_id, status="escalated",
                    final_output=f"Input safety violation: {input_verdict.blocked_reason}",
                    steps_taken=0, history=[], errors=errors,
                )

        status = "completed"

        # 3. Main ReAct loop
        while steps_taken < self.config.max_steps:
            steps_taken += 1

            # A. Plan the next action
            try:
                action = await self.planner.plan(
                    case, shieldai_feedback="; ".join(errors) if errors else None,
                )
            except Exception as e:
                errors.append(f"Planning failed: {str(e)}")
                status = "failed"
                break

            # B. Loop detection
            try:
                self.loop_detector.check_for_loops(history + [action])
                history.append(action)
            except RunawayLoopError as e:
                errors.append(str(e))
                status = "failed"
                try:
                    self._execute_transactional(
                        case, action_name="escalate_loop",
                        actor_id=actor.actor_id, next_state=CaseState.ESCALATED,
                        correlation_id=correlation_id,
                        idempotency_key=f"{idempotency_key}-loop-escalate",
                        step=steps_taken,
                    )
                except Exception as ex:
                    errors.append(f"State escalation commit failed: {str(ex)}")
                break

            # C. Execute the planned tool
            try:
                tool_result = await self.tool_registry.validate_and_execute(
                    action.tool_name, action.parameters, case,
                )
            except Exception as e:
                errors.append(f"Tool '{action.tool_name}' execution failed: {str(e)}")
                try:
                    self._execute_transactional(
                        case,
                        action_name=f"failed_tool_{action.tool_name}",
                        actor_id=actor.actor_id,
                        next_state=case.state,
                        correlation_id=correlation_id,
                        idempotency_key=f"{idempotency_key}-step-{steps_taken}-fail",
                        step=steps_taken,
                    )
                except Exception as ex:
                    errors.append(f"Checkpoint commit failed: {str(ex)}")
                status = "failed"
                break

            # D. IntermediateGuard
            if self.config.intermediate_guard_enabled and tool_result.success:
                citations = tuple(case.strategies[-1].citations) if case.strategies else ()
                claims = [action.thought] if action.thought else []
                inter_verdict = self.intermediate_guard.verify(
                    citations=citations, claims=claims,
                    section_texts={}, jurisdiction=case.jurisdiction,
                )
                if not inter_verdict.allowed:
                    errors.append(
                        f"Intermediate safety violation: {inter_verdict.blocked_reason}"
                    )
                    tool_result = ToolResult(
                        tool_name=action.tool_name, success=False,
                        output=f"Safety verification failed: {inter_verdict.blocked_reason}",
                    )

            # E. Termination / suspension
            if action.tool_name == "terminate":
                final_output = tool_result.output
                status = "completed"
                break
            if action.tool_name == "ask_user":
                final_output = tool_result.output
                status = "suspended"
                try:
                    self._execute_transactional(
                        case, action_name="ask_user_suspend",
                        actor_id=actor.actor_id, next_state=CaseState.INTAKE,
                        correlation_id=correlation_id,
                        idempotency_key=f"{idempotency_key}-suspend-{steps_taken}",
                        step=steps_taken,
                    )
                except Exception as ex:
                    errors.append(f"Suspend state transition failed: {str(ex)}")
                break

            # F. Commit step progress (uses transition_to which appends audit)
            try:
                self._execute_transactional(
                    case, action_name=f"step_{steps_taken}_{action.tool_name}",
                    actor_id=actor.actor_id, next_state=case.state,
                    correlation_id=correlation_id,
                    idempotency_key=f"{idempotency_key}-step-{steps_taken}",
                    step=steps_taken,
                )
            except Exception as e:
                errors.append(f"Step commit failed: {str(e)}")
                status = "failed"
                break
        else:
            errors.append("Max steps limit reached.")
            status = "failed"
            try:
                self._execute_transactional(
                    case, action_name="escalate_budget",
                    actor_id=actor.actor_id, next_state=CaseState.ESCALATED,
                    correlation_id=correlation_id,
                    idempotency_key=f"{idempotency_key}-budget-escalate",
                    step=steps_taken,
                )
            except Exception as ex:
                errors.append(f"Budget escalation failed: {str(ex)}")

        # 4. OutputGuard
        if self.config.output_guard_enabled and final_output:
            context = VerificationContext(
                citations=tuple(case.strategies[-1].citations) if case.strategies else (),
                draft=case.drafts[-1] if case.drafts else None,
            )
            output_verdict = self.output_guard.verify(final_output, context)
            final_output = output_verdict.sanitized_output
            if not output_verdict.allowed:
                errors.append(f"Output safety violation: {output_verdict.blocked_reason}")
                status = "escalated"

        return AgentResponse(
            case_id=case_id, status=status, final_output=final_output,
            steps_taken=steps_taken, history=history, errors=errors,
        )

    def _execute_transactional(
        self,
        case: Case,
        action_name: str,
        actor_id: str,
        next_state: CaseState,
        correlation_id: str,
        idempotency_key: str,
        step: int,
    ) -> None:
        """Commit Case state transition within a UnitOfWork transaction.

        passes through transition_to() when state changes — the domain
        appends audit events internally.  When state is unchanged the
        save alone provides a progress checkpoint (audit events are
        domain-owned and only generated by transitions).
        """
        expected_revision = case.revision

        if case.state != next_state:
            audit_id = self._audit_id(correlation_id, step, action_name)
            case.transition_to(
                action_name=action_name, actor_id=actor_id,
                next_state=next_state, versions=self.versions,
                correlation_id=correlation_id, audit_id=audit_id,
                expected_revision=expected_revision,
            )
            expected_revision += 1

        if self.config.transactional_commit:
            with UnitOfWork(self._conn):
                self.case_repo.save(
                    case, expected_revision=expected_revision,
                    idempotency_key=idempotency_key,
                )
        else:
            self.case_repo.save(
                case, expected_revision=expected_revision,
                idempotency_key=idempotency_key,
            )

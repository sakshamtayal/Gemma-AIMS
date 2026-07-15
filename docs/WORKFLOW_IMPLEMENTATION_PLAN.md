# Workflow Implementation Plan — `packages/workflow`

> **Status:** Draft | **Role:** Canonical Engineering Specification  
> **Author:** Principal Software Architect  
> **Milestone:** Milestone 5 — Workflow Orchestration Layer  

---

## 1. Package Vision

The `packages/workflow` package is the central coordination brain of NyayaBot. It implements a **Bounded Observe-Act State Machine** (ReAct loop orchestrator) that executes inside explicit, deterministic `Case` states. It is the single orchestrator that coordinates the lifecycle transitions, executes tools, queries RAG, feeds the AI Engine, runs ShieldAI guardrails, and commits transactional updates. 

Workflow is designed as a pure coordination layer: it does **not** perform legal analysis, database mutations, safety scoring, or prompt templating directly. It manages the flow of control, retry bounds, transaction boundaries, and state transitions to ensure safe, reproducible, and offline-first legal work.

---

## 2. Architectural Responsibilities

The package is strictly bounded. It has direct responsibilities and clear limits:

### Workflow OWNED Responsibilities
* **Command Execution:** Dispatches and coordinates command execution (`create_case`, `record_fact`, `request_research`, etc.).
* **Case Lifecycle Orchestration:** Triggers state transitions of the `Case` aggregate root.
* **Orchestration Pipelines:** Executes the ReAct sequence: pre-LLM InputGuard $\rightarrow$ RAG retrieval $\rightarrow$ LLM generation $\rightarrow$ post-LLM OutputGuard $\rightarrow$ database save.
* **Tool Brokerage:** Discovery, parameter validation, and execution of registered capabilities (tools).
* **Retry and Cooldown Coordination:** Limits retries for transient model failures and routes to fallbacks on persistent adapter failures.
* **Transaction and Unit of Work:** Executes operations within atomic database transactions.
* **Resume & Crash Recovery:** Reconstructs the active ReAct context by reading the `Case` object and querying its related `Timeline` and `AuditEvent` list.
* **Event Sequencing:** Formulates and commits event histories (`fact_confirmed`, `authority_retrieved`, `export_approved`, etc.).

### Workflow FORBIDDEN Responsibilities
* **No AI Inference:** Must call `packages/ai` for text/structured generation.
* **No Prompt Construction:** Must use templates from `packages/ai/templates/` via `PromptBuilder`.
* **No Citation Parsing/Verification:** Must delegate citation regex parsing and anchor checking to `packages/rag` and `packages/shieldai`.
* **No Database Schema or SQL:** Must use repositories from `packages/database`.
* **No HTTP, REST, WebSockets:** Must be a pure library; HTTP API routing belongs to `packages/api`.
* **No UI/Frontend:** Completely decoupled from presentation.
* **No Business Rule Definitions:** Legal rules are defined in ShieldAI policy packs or template contexts, not inside Workflow execution logic.

---

## 3. Dependency Graph

Workflow resides immediately below the API layer and above the engine layers:

```
                  ┌──────────────────┐
                  │   packages/api   │ (HTTP / WS routing - upstream)
                  └────────┬─────────┘
                           │
                  ┌────────▼─────────┐
                  │packages/workflow │ (This package - orchestrator)
                  └────────┬─────────┘
         ┌─────────────────┼─────────────────┐
 ┌───────▼──────┐   ┌──────▼──────┐   ┌──────▼──────┐
 │ packages/ai  │   │ packages/rag│   │packages/shieldai
 └───────┬──────┘   └──────┬──────┘   └──────┬──────┘
         │                 │                 │
         └─────────────────┼─────────────────┘
                  ┌────────▼─────────┐
                  │packages/database │ (Atomic transaction/repository root)
                  └────────┬─────────┘
                  ┌────────▼─────────┐
                  │ packages/domain  │ (Core entities & value objects)
                  └──────────────────┘
```

### Dependency Rules:
1. `packages/workflow` may import from `domain`, `database`, `ai`, `rag`, and `shieldai`.
2. Sibling packages (`ai`, `rag`, `shieldai`) **must never** import from `packages/workflow`.
3. Upstream packages (`api`, `ui`) **must never** be imported by `packages/workflow`.

---

## 4. File Structure

```
packages/workflow/
├── __init__.py                  # Public exports (Orchestrator, Planner, ToolRegistry)
├── errors.py                    # WorkflowException hierarchy
├── config.py                    # WorkflowConfig (step counts, timeout rules)
├── orchestrator.py              # Main ReAct loop and transaction supervisor
├── planner.py                   # Translates Case state to AIRequest and executes step plans
├── state_machine.py             # Evaluates valid lifecycle state transitions
├── tool_registry.py             # Discovery, registration, and dispatch of tools
├── loop_detector.py             # Runaway/infinite repetition protection
├── tools/
│   ├── __init__.py
│   ├── base.py                  # Base class for tools (Tool Protocol)
│   ├── search_laws.py           # Wraps RAG retrieval for statutory lookups
│   ├── search_judgments.py      # Wraps RAG retrieval for court cases
│   ├── ask_user.py              # Requests clarification or feedback
│   ├── draft_notice.py          # Assembles notice templates
│   ├── draft_rti.py             # Assembles Right to Information forms
│   ├── draft_complaint.py       # Assembles draft complaints
│   ├── verify_citation.py       # Interacts with ShieldAI citation checker
│   └── terminate.py             # Resolves case state to target goal and stops
└── tests/
    ├── __init__.py
    ├── test_errors.py
    ├── test_config.py
    ├── test_orchestrator.py
    ├── test_planner.py
    ├── test_state_machine.py
    ├── test_tool_registry.py
    ├── test_loop_detector.py
    ├── test_tools.py            # Individual verification of the 8 tools
    └── test_boundary.py         # AST package boundaries validation
```

---

## 5. Public Interfaces

```python
# packages/workflow/state_machine.py
from enum import Enum
from packages.domain import Case

class SessionState(Enum):
    OPEN = "Open"
    INTAKE = "Intake"
    RESEARCHING = "Researching"
    PLANNING = "Planning"
    DRAFTING = "Drafting"
    REVIEW = "Review"
    CLOSED = "Closed"
    ESCALATED = "Escalated"
    ARCHIVED = "Archived"

class WorkflowStateMachine:
    @staticmethod
    def can_transition(current: SessionState, target: SessionState) -> bool:
        """Evaluate if the transition is allowed by DOMAIN_MODEL.md state chart."""
        ...

# packages/workflow/tool_registry.py
from typing import Protocol, Dict, Any, Optional
from packages.domain import Case

class ToolResult:
    def __init__(self, tool_name: str, success: bool, output: str, error_message: Optional[str] = None):
        self.tool_name = tool_name
        self.success = success
        self.output = output
        self.error_message = error_message

class Tool(Protocol):
    name: str
    description: str
    parameters: dict
    requires_shieldai: bool
    is_readonly: bool
    timeout_s: float
    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        """Executes a deterministic capability."""
        ...

class ToolRegistry:
    def __init__(self) -> None:
        self._tools: Dict[str, Tool] = {}
    def register(self, tool: Tool) -> None: ...
    def get(self, name: str) -> Optional[Tool]: ...
    def validate_and_execute(self, name: str, params: Dict[str, Any], case: Case) -> ToolResult: ...

# packages/workflow/planner.py
from typing import Dict, Any, Optional
from packages.domain import Case
from packages.ai import InferenceEngine, PromptBuilder
from packages.ai.interfaces import AIRequest, AIResponse

class AgentAction:
    def __init__(self, tool_name: str, parameters: Dict[str, Any], thought: str):
        self.tool_name = tool_name
        self.parameters = parameters
        self.thought = thought

class WorkflowPlanner:
    def __init__(self, engine: InferenceEngine, builder: PromptBuilder):
        self.engine = engine
        self.builder = builder
    async def plan(self, case: Case, shieldai_feedback: Optional[str] = None) -> AgentAction:
        """Constructs AIRequest, queries the InferenceEngine, and parses structured output."""
        ...

# packages/workflow/orchestrator.py
from typing import Optional
from packages.domain import Case
from packages.database.interfaces import CaseRepository
from packages.shieldai.guards import InputGuard, OutputGuard, IntermediateGuard
from packages.ai import InferenceEngine, PromptBuilder

class WorkflowOrchestrator:
    def __init__(
        self,
        case_repo: CaseRepository,
        engine: InferenceEngine,
        prompt_builder: PromptBuilder,
        input_guard: InputGuard,
        intermediate_guard: IntermediateGuard,
        output_guard: OutputGuard,
        tool_registry: ToolRegistry,
    ):
        self.case_repo = case_repo
        self.planner = WorkflowPlanner(engine, prompt_builder)
        self.input_guard = input_guard
        self.intermediate_guard = intermediate_guard
        self.output_guard = output_guard
        self.tool_registry = tool_registry
        
    async def run_step(self, case_id: str) -> Case:
        """Runs a single ReAct step: Observe, Plan, Validate, Execute, Guard, Commit."""
        ...
```

---

## 6. Execution Pipeline

Every step inside the workflow execution must follow this deterministic flow:

```
[Observe Case State]
         │
         ▼
[InputGuard Validation] ──(Violation)──► [Refusal / Escalate State]
         │                                       │
      (Allow)                                    │
         ▼                                       │
   [Plan Action]                                 │
         │                                       │
         ▼                                       │
  [Execute Tool] ◄───────────────────────────────┘
         │
         ▼
[IntermediateGuard (Grounding)] ──(Contradict/Hallucination)──► [Suppress / Correct]
         │
       (Pass)
         ▼
[OutputGuard (PII/Disclaimer)] ──(PII Found)──► [Redact Content]
         │
       (Pass)
         ▼
[Transactional Commit] (Atomic save of Case + Events + Audit log)
         │
         ▼
[Dispatch Domain Events]
```

---

## 7. Operational Design (Retry, Recovery, and Transaction Coordination)

### Transaction Coordination
All state changes within a ReAct step must execute inside an **atomic unit of work**. The `CaseRepository.commit()` must encompass:
1. Mutating the Case state (lifecycle status, facts, strategy updates).
2. Appending the `AuditEvent` to the Case log.
3. Adding the `TimelineEvent` records.
Any exception during this sequence aborts the transaction, rolls back the connection, and leaves the database in its previous valid state.

### Failure Recovery & Resume Strategy
* **Event-Driven Reconstruction:** Since event sourcing is not used, the orchestrator reconstructs the active ReAct context by reading the `Case` object and querying its related `Timeline` and `AuditEvent` list.
* **Crash-Resistance:** If the process crashes mid-step, the next execution reads the state of the aggregate root. If the state is `Researching` or `Planning` and the maximum step count is not exceeded, the orchestrator continues from the last recorded checkpoint.
* **Idempotency:** Tool execution must be idempotent. Repeating a tool call with the same inputs must return the same result and must not duplicate events or DB records.

### Retry Strategy
* **Transient LLM Failures:** Retry logic for HTTP timeouts or network disconnects is handled by the `BaseHTTPAdapter` (tenacity) inside `packages/ai`. 
* **Model Rate-Limit/Exhaustion:** If the primary AI engine fails with `BackendFallbackExhaustedError`, the orchestrator marks the current step as failed, records the error in the audit log, commits the partial Case state, and gracefully transitions the Case state to `Escalated`.
* **Execution Limit Gates:** The ReAct loop terminates with `MaxStepsExceededError` if it runs for more than 15 steps without reaching the `terminate` action.

---

## 8. State Transition Model

Case state transitions are validated by `state_machine.py` before execution. The allowed pathways from `DOMAIN_MODEL.md` are:

| Initial State | Allowed Target States | Triggering Action/Command |
|---|---|---|
| `Open` | `Intake`, `Archived` | `create_case`, `delete_case` |
| `Intake` | `Researching`, `Escalated` | `record_fact`, `request_research` |
| `Researching` | `Planning`, `Escalated` | `select_strategy` |
| `Planning` | `Drafting`, `Verify`, `Escalated` | `request_draft`, `verify_citation` |
| `Drafting` | `Verify`, `Review` | `request_draft`, `approve_export` |
| `Verify` | `ClarifyFacts` (Intake), `Drafting` | `verification_failed`, `record_fact` |
| `Review` | `Closed` | `approve_export` |
| `Escalated` | `Review` | Human review intervention |
| `Closed` | `Archived` | `delete_case` |

---

## 9. Atomic Implementation Tasks

To implement `packages/workflow` in clean, parallelizable steps, the workflow is divided into 6 distinct tasks:

### Task 5.1: Scaffold and Configuration
* **Description:** Create the package structure, exceptions, and `WorkflowConfig` parameters.
* **Files Created:**
  * `packages/workflow/__init__.py`
  * `packages/workflow/errors.py`
  * `packages/workflow/config.py`
* **Unit Tests:** `test_errors.py`, `test_config.py`
* **Definition of Done:** Config values load with defaults, exceptions inherit from a base `WorkflowException`, and imports are clean.

### Task 5.2: State Machine and Loop Detector
* **Description:** Implement `WorkflowStateMachine` for state charts and the loop detector to catch repeated consecutive actions.
* **Files Created:**
  * `packages/workflow/state_machine.py`
  * `packages/workflow/loop_detector.py`
* **Unit Tests:**
  * `test_state_machine.py`: Validate all transition rules, reject invalid transitions.
  * `test_loop_detector.py`: Detect when 3 identical actions are scheduled and trigger refusal.
* **Definition of Done:** Zero incorrect transitions allowed; loop detector successfully flags repeated identical outputs.

### Task 5.3: Tool Registry and Protocol Base
* **Description:** Implement the abstract base class and registration mechanisms for execution tools.
* **Files Created:**
  * `packages/workflow/tools/__init__.py`
  * `packages/workflow/tools/base.py`
  * `packages/workflow/tool_registry.py`
* **Unit Tests:** `test_tool_registry.py`
* **Definition of Done:** Registered tools can be looked up; invalid tool names raise `ToolExecutionError`; parameters are validated against tool schema.

### Task 5.4: Tool Implementations (The 8 Tools)
* **Description:** Create concrete implementations for each of the 8 tools.
* **Files Created:**
  * `packages/workflow/tools/search_laws.py` (queries RAG `search` for statutes)
  * `packages/workflow/tools/search_judgments.py` (queries RAG `search` for cases)
  * `packages/workflow/tools/ask_user.py` (suspends loop, requests input)
  * `packages/workflow/tools/draft_notice.py` (assembles drafts)
  * `packages/workflow/tools/draft_rti.py` (assembles Right to Information drafts)
  * `packages/workflow/tools/draft_complaint.py` (assembles complaint templates)
  * `packages/workflow/tools/verify_citation.py` (resolves citations with ShieldAI)
  * `packages/workflow/tools/terminate.py` (exits ReAct loop)
* **Unit Tests:** `test_tools.py`
* **Definition of Done:** Each tool executes and returns a well-formed `ToolResult`. Tools correctly interact with downstream RAG and ShieldAI systems.

### Task 5.5: The Planner and AI Synthesis
* **Description:** Implement the planner that projects the current `Case` workspace context into a structured `AIRequest` and parses the model response into `AgentAction`.
* **Files Created:**
  * `packages/workflow/planner.py`
* **Unit Tests:** `test_planner.py`
* **Definition of Done:** Context projection does not overflow token budgets; successfully parses GBNF structured JSON; falls back to escalation on parsing failure.

### Task 5.6: The Orchestrator and ReAct Loop
* **Description:** Implement the `WorkflowOrchestrator` which runs the observe-act loop, coordinates transactions, calls ShieldAI guardrails, and commits output.
* **Files Created:**
  * `packages/workflow/orchestrator.py`
* **Unit Tests:** `test_orchestrator.py`
* **Integration Tests:** `test_integration.py` (mocked AI/RAG/ShieldAI, real database and domain packages)
* **Definition of Done:** Orchestrator executes full ReAct loop step-by-step; transactions roll back on tool failure; checkpoints are saved correctly.

---

## 10. Package Completion Criteria

The Workflow package is ready to be frozen when:
1. **Total tests:** $\ge 65$ passing unit and integration tests.
2. **Coverage:** $\ge 90\%$ statement coverage for orchestration components.
3. **AST boundary check:** `test_boundary.py` verifies zero imports from `packages/api` or `packages/ui`.
4. **Standalone install:** `pip install -e packages/workflow` completes successfully with dependencies resolve from standard directories.
5. **No regression:** All existing package tests (Domain, Database, AI, RAG, ShieldAI) remain green.

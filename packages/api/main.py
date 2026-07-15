"""NyayaBot API — FastAPI application entrypoint.

Thin HTTP layer. All business logic goes through packages/workflow.
"""

import sqlite3
from fastapi import FastAPI
from packages.api.routers.cases import router as cases_router
from packages.api.schemas import HealthResponse
from packages.api.errors import ERROR_HANDLERS

app = FastAPI(
    title="NyayaBot API",
    description="Offline-first AI Legal Agent for Indian citizens",
    version="1.0.0",
)

# Register error handlers
for exc_type, handler in ERROR_HANDLERS.items():
    app.add_exception_handler(exc_type, handler)

# Register routers
app.include_router(cases_router)

# Orchestrator singleton — initialized lazily
_orchestrator = None


def init_orchestrator(db_path: str = ":memory:"):
    """Initialize the Workflow orchestrator with all dependencies."""
    global _orchestrator
    import sqlite3
    from packages.database.interfaces import CaseRepository
    from packages.database.repositories.case_repo import SQLiteCaseRepository
    from packages.database.migrations import migrate
    from packages.ai import InferenceEngine, PromptBuilder
    from packages.ai.adapters.openai_style import OpenAIStyleAdapter
    from packages.shieldai import InputGuard, IntermediateGuard, OutputGuard
    from packages.shieldai.citation.existence import CitationExistenceChecker
    from packages.workflow import Orchestrator, WorkflowConfig
    from packages.workflow.tool_registry import ToolRegistry
    from packages.workflow.tools.search_laws import SearchLawsTool
    from packages.workflow.tools.terminate import TerminateTool
    from packages.workflow.tools.ask_user import AskUserTool

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    migrate(conn)

    repo = SQLiteCaseRepository(conn)
    adapter = OpenAIStyleAdapter(endpoint_url="http://localhost:11434/v1", model_name="gemma3")
    engine = InferenceEngine(primary_adapter=adapter)
    builder = PromptBuilder()
    input_guard = InputGuard()
    existence = CitationExistenceChecker(repo)  # XXX: repo is not CorpusRepository — placeholder
    from packages.shieldai.citation.integrity import CitationIntegrityChecker
    from packages.shieldai.citation.verifier import CitationVerifier
    intermediate_guard = IntermediateGuard(existence)
    output_guard = OutputGuard()

    registry = ToolRegistry()
    registry.register(TerminateTool())
    registry.register(AskUserTool())

    _orchestrator = Orchestrator(
        case_repo=repo, conn=conn, engine=engine, prompt_builder=builder,
        input_guard=input_guard, intermediate_guard=intermediate_guard,
        output_guard=output_guard, tool_registry=registry,
        config=WorkflowConfig(transactional_commit=False),
    )


def get_orchestrator():
    return _orchestrator


@app.get("/", response_model=HealthResponse)
async def root():
    return HealthResponse()


@app.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse()

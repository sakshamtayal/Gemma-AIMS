"""NyayaBot API — FastAPI application entrypoint.

Startup:
  uvicorn packages.api.main:app --host 0.0.0.0 --port 8000

Or via the run script:
  python packages/api/run.py

Gemma connection — set these env vars (defaults to Ollama on localhost:11434):
  NYAYABOT_GEMMA_URL=http://localhost:11434/v1
  NYAYABOT_GEMMA_MODEL=gemma3
  NYAYABOT_DB_PATH=nyayabot.db
"""

import os
import sqlite3
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from packages.api.routers.cases import router as cases_router
from packages.api.schemas import HealthResponse
from packages.api.errors import ERROR_HANDLERS

# Orchestrator singleton
_orchestrator = None


def _init_orchestrator():
    """Wire all dependencies and start the Workflow orchestrator."""
    global _orchestrator

    gemma_url = os.getenv("NYAYABOT_GEMMA_URL", "http://localhost:11434/v1")
    gemma_model = os.getenv("NYAYABOT_GEMMA_MODEL", "gemma3")
    db_path = os.getenv("NYAYABOT_DB_PATH", os.path.expanduser("~/.nyayabot/nyayabot.db"))

    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    from packages.database.repositories.case_repo import SQLiteCaseRepository
    from packages.database.migrations import migrate
    from packages.ai import InferenceEngine, PromptBuilder
    from packages.ai.adapters.openai_style import OpenAIStyleAdapter
    from packages.shieldai import InputGuard, IntermediateGuard, OutputGuard
    from packages.shieldai.citation.existence import CitationExistenceChecker
    from packages.shieldai.citation.integrity import CitationIntegrityChecker
    from packages.workflow import Orchestrator, WorkflowConfig
    from packages.workflow.tool_registry import ToolRegistry
    from packages.workflow.tools.terminate import TerminateTool
    from packages.workflow.tools.ask_user import AskUserTool

    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    migrate(conn)

    repo = SQLiteCaseRepository(conn)

    # Model routing: DeepSeek V4 Pro (fast cloud) primary, local Gemma fallback
    deepseek_key = os.getenv("DEEPSEEK_API_KEY", "")
    if deepseek_key:
        adapter = OpenAIStyleAdapter(
            endpoint_url="https://api.deepseek.com/chat/completions",
            model_name="deepseek-chat",
            api_key=deepseek_key,
        )
        fallback = OpenAIStyleAdapter(endpoint_url=gemma_url, model_name=gemma_model)
        engine = InferenceEngine(primary_adapter=adapter, fallback_adapter=fallback)
    else:
        adapter = OpenAIStyleAdapter(endpoint_url=gemma_url, model_name=gemma_model)
        engine = InferenceEngine(primary_adapter=adapter)
    builder = PromptBuilder()
    input_guard = InputGuard()
    existence = CitationExistenceChecker(repo)
    integrity = CitationIntegrityChecker()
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    _init_orchestrator()
    yield


app = FastAPI(
    title="NyayaBot API",
    description="Offline-first AI Legal Agent for Indian citizens",
    version="1.0.0",
    lifespan=lifespan,
)

for exc_type, handler in ERROR_HANDLERS.items():
    app.add_exception_handler(exc_type, handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(cases_router)


@app.get("/")
async def root():
    orch_ready = _orchestrator is not None
    return {"status": "healthy" if orch_ready else "initializing",
            "version": "1.0.0",
            "packages": {"domain": "1.0.0", "database": "1.0.0", "ai": "1.0.0",
                         "rag": "1.0.0", "shieldai": "1.0.0", "workflow": "1.0.0"}}


@app.get("/health")
async def health():
    orch_ready = _orchestrator is not None
    return {"status": "healthy" if orch_ready else "initializing",
            "version": "1.0.0",
            "packages": {}}

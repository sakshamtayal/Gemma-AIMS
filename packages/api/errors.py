"""API error handlers — translate Workflow exceptions to HTTP status codes."""

from fastapi import Request
from fastapi.responses import JSONResponse
from packages.workflow.errors import (
    WorkflowException,
    StateMachineError,
    InvalidStateTransitionError,
    ToolNotFoundError,
    ToolParameterError,
    LoopDetectionError,
    MaxStepsExceededError,
)


async def workflow_exception_handler(request: Request, exc: WorkflowException):
    return JSONResponse(
        status_code=422,
        content={"error": type(exc).__name__, "detail": str(exc)},
    )


async def state_machine_error_handler(request: Request, exc: StateMachineError):
    return JSONResponse(
        status_code=409,
        content={"error": "StateMachineError", "detail": str(exc)},
    )


async def not_found_handler(request: Request, exc: ToolNotFoundError):
    return JSONResponse(
        status_code=404,
        content={"error": "ToolNotFoundError", "detail": str(exc)},
    )


async def validation_error_handler(request: Request, exc: ToolParameterError):
    return JSONResponse(
        status_code=400,
        content={"error": "ToolParameterError", "detail": str(exc)},
    )


async def generic_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"error": "InternalServerError", "detail": "An unexpected error occurred."},
    )


ERROR_HANDLERS = {
    WorkflowException: workflow_exception_handler,
    StateMachineError: state_machine_error_handler,
    InvalidStateTransitionError: state_machine_error_handler,
    ToolNotFoundError: not_found_handler,
    ToolParameterError: validation_error_handler,
    LoopDetectionError: workflow_exception_handler,
    MaxStepsExceededError: workflow_exception_handler,
    Exception: generic_exception_handler,
}

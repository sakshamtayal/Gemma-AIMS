"""AI Interfaces and Schemas for NyayaBot.

Contains Pydantic V2 schemas for request and response structures,
along with the abstract base class for model adapters.
"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict, field_serializer, field_validator


class AIRequest(BaseModel):
    """A structured inquiry or context slice dispatched to the AI Engine."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    case_id: str = Field(..., min_length=1)
    action_context: str = Field(..., min_length=1, description="Normalized context projection of current Case state.")
    system_instruction: str = Field(..., min_length=1, description="The worker system instruction/persona template name.")
    user_query: Optional[str] = Field(None, description="Optional original narrative or user question.")
    response_schema: Optional[type[BaseModel]] = Field(None, description="Compiled schema class expected on output.")
    temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    max_tokens: int = Field(default=1024, ge=1)

    @classmethod
    def _find_subclass_by_name(cls, base: type, name: str) -> Optional[type]:
        for sub in base.__subclasses__():
            if sub.__name__ == name:
                return sub
            res = cls._find_subclass_by_name(sub, name)
            if res is not None:
                return res
        return None

    @field_validator("response_schema", mode="before")
    @classmethod
    def validate_response_schema(cls, val: Any) -> Any:
        if isinstance(val, str):
            resolved = cls._find_subclass_by_name(BaseModel, val)
            if resolved is not None:
                return resolved
            raise ValueError(f"Unknown response_schema: {val}")
        return val

    @field_serializer("response_schema", when_used="json")
    def serialize_response_schema(self, val: Optional[type[BaseModel]]) -> Optional[str]:
        return val.__name__ if val is not None else None


class AIResponse(BaseModel):
    """A completely normalized, schema-validated reasoning output and action payload."""

    raw_output: str
    parsed_proposal: Optional[Dict[str, Any]] = None
    input_tokens_used: int = Field(ge=0)
    output_tokens_used: int = Field(ge=0)
    matched_schema_name: Optional[str] = None
    latency_ms: float = Field(ge=0.0, allow_inf_nan=False)


class AIModelAdapter(ABC):
    """Abstract interface supporting interchangeable model backends."""

    @abstractmethod
    async def complete(
        self,
        prompt: str,
        response_schema: Optional[type[BaseModel]] = None,
        temperature: float = 0.1,
        max_tokens: int = 1024,
    ) -> AIResponse:
        """Executes a sync/async raw text-completion or structured completion loop."""
        pass

    @abstractmethod
    def count_tokens(self, text: str) -> int:
        """Deterministically calculates character tokens using standard BPE approximation."""
        pass


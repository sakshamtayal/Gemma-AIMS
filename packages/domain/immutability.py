"""Small, dependency-free helpers for immutable domain value graphs."""

from collections.abc import Mapping
from datetime import date, datetime
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping as TypingMapping


def freeze_value(value: Any) -> Any:
    """Recursively freeze supported values held by domain entities.

    Domain objects must not expose mutable nested dictionaries or collections.
    Unsupported mutable objects are rejected instead of being retained by
    reference, because that would violate an entity's immutability contract.
    """
    if value is None or isinstance(value, (str, bytes, int, float, bool, date, datetime, Enum)):
        return value
    if isinstance(value, Mapping):
        return freeze_mapping(value)
    if isinstance(value, (tuple, list)):
        return tuple(freeze_value(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return frozenset(freeze_value(item) for item in value)
    dataclass_params = getattr(type(value), "__dataclass_params__", None)
    if dataclass_params is not None and dataclass_params.frozen:
        return value
    raise TypeError(f"Unsupported mutable domain value type: {type(value).__name__}")


def freeze_mapping(value: Mapping[str, Any]) -> TypingMapping[str, Any]:
    """Return a recursively immutable mapping with string keys."""
    frozen = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise TypeError("Domain mapping keys must be strings.")
        frozen[key] = freeze_value(item)
    return MappingProxyType(frozen)

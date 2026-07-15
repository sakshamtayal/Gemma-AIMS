"""Serializers for NyayaBot AI Layer.

Provides utilities for recursively freezing dictionaries, converting complex types
to JSON-serializable types, and a custom JSON encoder supporting mapping proxies
and Pydantic models.
"""

import collections.abc
import json
from types import MappingProxyType
from typing import Any
from pydantic import BaseModel


def freeze_dict(obj: Any) -> Any:
    """Recursively converts dicts/mappings to MappingProxyType, and lists/tuples/sets to tuple."""
    if isinstance(obj, collections.abc.Mapping):
        return MappingProxyType({k: freeze_dict(v) for k, v in obj.items()})
    elif isinstance(obj, (str, bytes)):
        return obj
    elif isinstance(obj, (list, tuple, set)):
        return tuple(freeze_dict(x) for x in obj)
    return obj


def to_serializable(obj: Any) -> Any:
    """Recursively unfreezes mapping proxies, Pydantic models, and custom types into standard JSON-serializable types."""
    if isinstance(obj, BaseModel):
        return to_serializable(obj.model_dump())
    elif isinstance(obj, type):
        return obj.__name__
    elif isinstance(obj, (MappingProxyType, collections.abc.Mapping)):
        return {str(k): to_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, bytes):
        return obj.decode('utf-8', errors='replace')
    elif isinstance(obj, str):
        return obj
    elif isinstance(obj, collections.abc.Iterable):
        return [to_serializable(x) for x in obj]
    if hasattr(obj, "to_dict") and callable(obj.to_dict):
        return to_serializable(obj.to_dict())
    return obj


class MappingProxyJSONEncoder(json.JSONEncoder):
    """Custom json.JSONEncoder supporting MappingProxyType, BaseModel classes, and instances."""

    def default(self, obj: Any) -> Any:
        if isinstance(obj, MappingProxyType):
            return dict(obj)
        elif isinstance(obj, BaseModel):
            return obj.model_dump()
        elif isinstance(obj, type):
            return obj.__name__
        try:
            return super().default(obj)
        except TypeError:
            try:
                res = to_serializable(obj)
                if res is obj and not isinstance(obj, (dict, list, tuple, str, int, float, bool, type(None))):
                    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")
                if not isinstance(res, (dict, list, tuple, str, int, float, bool, type(None))):
                    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")
                return res
            except Exception as e:
                if isinstance(e, TypeError):
                    raise e
                raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable") from e

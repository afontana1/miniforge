from __future__ import annotations

import dataclasses
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import UUID


def jsonable_encoder(obj: Any) -> Any:
    """Convert common Python objects into JSON-serializable structures."""
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, (datetime, date, time)):
        return obj.isoformat()
    if isinstance(obj, (UUID, Path)):
        return str(obj)
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, Enum):
        return obj.value
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {field.name: jsonable_encoder(getattr(obj, field.name)) for field in dataclasses.fields(obj)}
    if isinstance(obj, dict):
        return {str(jsonable_encoder(k)): jsonable_encoder(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set, frozenset)):
        return [jsonable_encoder(item) for item in obj]
    if hasattr(obj, "model_dump") and callable(obj.model_dump):  # pydantic-ish compatibility
        return jsonable_encoder(obj.model_dump())
    if hasattr(obj, "dict") and callable(obj.dict):
        return jsonable_encoder(obj.dict())
    if hasattr(obj, "__dict__"):
        return {k: jsonable_encoder(v) for k, v in vars(obj).items() if not k.startswith("_")}
    return obj

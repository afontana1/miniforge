from __future__ import annotations

import dataclasses
import inspect
from typing import Any, get_args, get_origin


class ValidationError(Exception):
    def __init__(self, errors: list[dict[str, Any]]) -> None:
        self.errors = errors
        super().__init__(str(errors))


class Body:
    """Marker for body-bound parameters.

    Example:
        async def create_user(user: User = Body()): ...
    """

    def __init__(self, default: Any = inspect.Parameter.empty, embed: bool = False) -> None:
        self.default = default
        self.embed = embed


def is_body_marker(value: Any) -> bool:
    return isinstance(value, Body)


def schema_for_type(annotation: Any) -> dict[str, Any]:
    if annotation is inspect.Parameter.empty or annotation is Any:
        return {"type": "any"}

    origin = get_origin(annotation)
    args = get_args(annotation)

    if origin in {list, tuple}:
        return {"type": "array", "items": schema_for_type(args[0] if args else Any)}

    if dataclasses.is_dataclass(annotation):
        props = {}
        required = []
        for field in dataclasses.fields(annotation):
            props[field.name] = schema_for_type(field.type)
            if field.default is dataclasses.MISSING and field.default_factory is dataclasses.MISSING:
                required.append(field.name)
        schema = {"type": "object", "properties": props}
        if required:
            schema["required"] = required
        return schema

    mapping = {str: "string", int: "integer", float: "number", bool: "boolean", dict: "object"}
    if annotation in mapping:
        return {"type": mapping[annotation]}
    return {"type": getattr(annotation, "__name__", str(annotation))}


def coerce_value(value: Any, annotation: Any, loc: list[str]) -> Any:
    if annotation is inspect.Parameter.empty or annotation is Any:
        return value

    origin = get_origin(annotation)
    args = get_args(annotation)

    if origin in {list, tuple}:
        if not isinstance(value, list):
            raise ValidationError([{"loc": loc, "msg": "Expected list", "type": "type_error.list"}])
        inner = args[0] if args else Any
        casted = [coerce_value(item, inner, loc + [str(index)]) for index, item in enumerate(value)]
        return tuple(casted) if origin is tuple else casted

    if dataclasses.is_dataclass(annotation):
        if not isinstance(value, dict):
            raise ValidationError([{"loc": loc, "msg": "Expected object", "type": "type_error.object"}])
        kwargs = {}
        errors: list[dict[str, Any]] = []
        for field in dataclasses.fields(annotation):
            field_loc = loc + [field.name]
            if field.name in value:
                try:
                    kwargs[field.name] = coerce_value(value[field.name], field.type, field_loc)
                except ValidationError as exc:
                    errors.extend(exc.errors)
            elif field.default is not dataclasses.MISSING:
                kwargs[field.name] = field.default
            elif field.default_factory is not dataclasses.MISSING:  # type: ignore[attr-defined]
                kwargs[field.name] = field.default_factory()  # type: ignore[misc]
            else:
                errors.append({"loc": field_loc, "msg": "Field required", "type": "value_error.missing"})
        if errors:
            raise ValidationError(errors)
        return annotation(**kwargs)

    try:
        if annotation is bool:
            if isinstance(value, bool):
                return value
            normalized = str(value).lower()
            if normalized in {"true", "1", "yes", "on"}:
                return True
            if normalized in {"false", "0", "no", "off"}:
                return False
            raise ValueError
        if annotation is str:
            return str(value)
        if annotation in {int, float}:
            return annotation(value)
        if annotation is dict:
            if isinstance(value, dict):
                return value
            raise ValueError
    except Exception:
        name = getattr(annotation, "__name__", str(annotation))
        raise ValidationError([{"loc": loc, "msg": f"Invalid {name}", "type": f"type_error.{name}"}])

    return value

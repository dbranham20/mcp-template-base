"""Make API responses small enough for a model to read. Pure functions, no network."""

from __future__ import annotations

from typing import Any

MAX_LIST = 24


def strip_nulls(value: Any) -> Any:
    """Drop None, {} and [] recursively, and print whole floats as ints."""
    if isinstance(value, dict):
        cleaned = {k: strip_nulls(v) for k, v in value.items()}
        return {k: v for k, v in cleaned.items() if v is not None and v != {} and v != []}
    if isinstance(value, list):
        return [strip_nulls(v) for v in value]
    if isinstance(value, float):
        return int(value) if value.is_integer() else round(value, 3)
    return value


def _numbers(items: list[Any]) -> list[float]:
    found: list[float] = []
    for item in items:
        last = item[-1] if isinstance(item, list) and item else item
        if isinstance(last, (int, float)) and not isinstance(last, bool):
            found.append(float(last))
    return found


def shrink(value: Any, max_list: int = MAX_LIST) -> Any:
    """strip_nulls, and replace lists longer than max_list with a short summary."""
    if isinstance(value, dict):
        return strip_nulls({k: shrink(v, max_list) for k, v in value.items()})
    if isinstance(value, list):
        if len(value) <= max_list:
            return [shrink(v, max_list) for v in value]
        summary: dict[str, Any] = {"count": len(value), "note": "long list summarised"}
        numbers = _numbers(value)
        if numbers:
            summary.update(min=min(numbers), max=max(numbers), avg=round(sum(numbers) / len(numbers), 1))
        return summary
    return strip_nulls(value)

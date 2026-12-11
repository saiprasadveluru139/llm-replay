"""Semantic request matching: decide whether two requests are "the same".

A replayed test never reproduces a recorded request byte for byte: providers
and clients attach volatile fields (response ids, creation timestamps,
request ids) that change on every call. Matching therefore compares a
canonical form of each request with those volatile fields removed, at any
depth. Everything else — model, messages, tool definitions, parameters —
must be exactly equal.
"""

from __future__ import annotations

from typing import Any

VOLATILE_FIELD_NAMES = frozenset(
    {
        "id",
        "request_id",
        "response_id",
        "created",
        "created_at",
        "timestamp",
        "object",
        "system_fingerprint",
    }
)


def remove_volatile_fields(value: Any) -> Any:
    """Return a copy of ``value`` with volatile fields removed at any depth."""
    if isinstance(value, dict):
        return {
            field_name: remove_volatile_fields(field_value)
            for field_name, field_value in value.items()
            if str(field_name).lower() not in VOLATILE_FIELD_NAMES
        }
    if isinstance(value, list):
        return [remove_volatile_fields(list_item) for list_item in value]
    return value


def requests_match(first_request: dict, second_request: dict) -> bool:
    """True when two requests are equal once volatile fields are removed."""
    return remove_volatile_fields(first_request) == remove_volatile_fields(second_request)

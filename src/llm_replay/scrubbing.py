"""Scrub secrets and personal data out of a value before it is stored.

The scrubber walks any JSON-shaped value (dictionaries, lists, strings,
numbers) and returns a scrubbed copy; the caller's value is never mutated.
Three kinds of content are replaced:

- Values under sensitive field names (``api_key``, ``authorization``, and
  friends) are replaced wholesale, at any depth, matched case-insensitively.
- Secret-shaped substrings inside strings — provider API keys, bearer
  tokens, and similar high-entropy credentials — are replaced in place.
- Email addresses inside strings are replaced in place.

Replacements use the placeholder ``[REDACTED]`` so a scrubbed cassette stays
readable and a reader can see that something was removed. Matching is
name- and pattern-based only: it cannot recognise a secret stored under an
innocent name with no recognisable shape, so review cassettes before
committing them, the same as any test fixture.
"""

from __future__ import annotations

import re
from typing import Any

REDACTED_PLACEHOLDER = "[REDACTED]"

SENSITIVE_FIELD_NAMES = frozenset(
    {
        "api_key",
        "apikey",
        "api-key",
        "access_token",
        "refresh_token",
        "id_token",
        "authorization",
        "proxy-authorization",
        "x-api-key",
        "password",
        "passwd",
        "secret",
        "client_secret",
        "private_key",
        "session_token",
        "auth_token",
        "bearer_token",
        "cookie",
        "set-cookie",
    }
)

SECRET_VALUE_PATTERNS = (
    # OpenAI / Anthropic style keys: sk-..., sk-ant-..., sk-proj-...
    re.compile(r"sk-(?:ant-|proj-)?[A-Za-z0-9_\-]{16,}"),
    # GitHub personal access tokens.
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    # AWS access key ids.
    re.compile(r"AKIA[0-9A-Z]{16}"),
    # Bearer tokens in header-style strings.
    re.compile(r"(?i)bearer\s+[A-Za-z0-9_\-\.=]{16,}"),
    # JSON Web Tokens (three base64url segments).
    re.compile(r"eyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"),
)

EMAIL_ADDRESS_PATTERN = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


def scrub_string_value(text: str) -> str:
    """Return ``text`` with secret-shaped substrings and emails redacted."""
    scrubbed_text = text
    for secret_pattern in SECRET_VALUE_PATTERNS:
        scrubbed_text = secret_pattern.sub(REDACTED_PLACEHOLDER, scrubbed_text)
    scrubbed_text = EMAIL_ADDRESS_PATTERN.sub(REDACTED_PLACEHOLDER, scrubbed_text)
    return scrubbed_text


def scrub_value(value: Any, additional_sensitive_field_names: Any = ()) -> Any:
    """Return a scrubbed deep copy of a JSON-shaped ``value``.

    ``additional_sensitive_field_names`` names extra fields whose values must
    be replaced wholesale (project-specific names the built-in list cannot
    know about).
    """
    sensitive_field_names = SENSITIVE_FIELD_NAMES | {
        str(field_name).lower() for field_name in additional_sensitive_field_names
    }
    return _scrub_value_recursively(value, sensitive_field_names)


def _scrub_value_recursively(value: Any, sensitive_field_names: frozenset) -> Any:
    if isinstance(value, dict):
        scrubbed_dictionary = {}
        for field_name, field_value in value.items():
            if str(field_name).lower() in sensitive_field_names:
                scrubbed_dictionary[field_name] = REDACTED_PLACEHOLDER
            else:
                scrubbed_dictionary[field_name] = _scrub_value_recursively(
                    field_value, sensitive_field_names
                )
        return scrubbed_dictionary
    if isinstance(value, list):
        return [
            _scrub_value_recursively(list_item, sensitive_field_names)
            for list_item in value
        ]
    if isinstance(value, str):
        return scrub_string_value(value)
    return value

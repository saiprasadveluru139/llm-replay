"""Tests for the secret/PII scrubber."""

from llm_replay.scrubbing import REDACTED_PLACEHOLDER, scrub_value


def test_sensitive_field_values_are_replaced_at_any_depth():
    original_value = {
        "model": "example-model",
        "headers": {"Authorization": "Bearer abcdefghijklmnopqrstuvwxyz"},
        "messages": [{"role": "user", "content": "hello", "api_key": "sk-live-value"}],
    }

    scrubbed_value = scrub_value(original_value)

    assert scrubbed_value["headers"]["Authorization"] == REDACTED_PLACEHOLDER
    assert scrubbed_value["messages"][0]["api_key"] == REDACTED_PLACEHOLDER
    assert scrubbed_value["messages"][0]["content"] == "hello"
    assert scrubbed_value["model"] == "example-model"


def test_field_name_matching_is_case_insensitive():
    scrubbed_value = scrub_value({"API_KEY": "value", "Password": "value"})
    assert scrubbed_value == {"API_KEY": REDACTED_PLACEHOLDER, "Password": REDACTED_PLACEHOLDER}


def test_secret_shaped_substrings_inside_strings_are_replaced():
    scrubbed_text = scrub_value("my key is sk-ant-abcdefghijklmnopqrstuvwxyz ok")
    assert "sk-ant-" not in scrubbed_text
    assert REDACTED_PLACEHOLDER in scrubbed_text


def test_email_addresses_inside_strings_are_replaced():
    scrubbed_text = scrub_value("contact person@example.com for details")
    assert "person@example.com" not in scrubbed_text
    assert REDACTED_PLACEHOLDER in scrubbed_text


def test_additional_sensitive_field_names_are_honoured():
    scrubbed_value = scrub_value(
        {"tenant_reference": "internal-123"}, additional_sensitive_field_names=["tenant_reference"]
    )
    assert scrubbed_value["tenant_reference"] == REDACTED_PLACEHOLDER


def test_the_callers_value_is_never_mutated():
    original_value = {"api_key": "sk-live-value", "nested": [{"password": "hunter2"}]}
    scrub_value(original_value)
    assert original_value == {"api_key": "sk-live-value", "nested": [{"password": "hunter2"}]}


def test_non_string_scalars_pass_through_unchanged():
    assert scrub_value({"temperature": 0.7, "stream": True, "note": None}) == {
        "temperature": 0.7,
        "stream": True,
        "note": None,
    }

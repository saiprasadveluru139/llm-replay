"""Tests for the cassette format and the semantic request matcher."""

import pytest

from llm_replay.cassette import Cassette, RecordedInteraction
from llm_replay.matching import remove_volatile_fields, requests_match


def build_sample_request():
    return {
        "model": "example-model",
        "messages": [{"role": "user", "content": "What is the capital of France?"}],
        "temperature": 0,
    }


def test_cassette_round_trips_through_a_file(tmp_path):
    cassette = Cassette()
    cassette.append_interaction(
        RecordedInteraction(
            request=build_sample_request(),
            response={"choices": [{"message": {"content": "Paris"}}]},
        )
    )
    cassette.append_interaction(
        RecordedInteraction(
            request=build_sample_request(),
            response={"streamed_chunks": [{"delta": "Par"}, {"delta": "is"}]},
        )
    )

    cassette_file_path = tmp_path / "sample_cassette.json"
    cassette.save_to_file(cassette_file_path)
    loaded_cassette = Cassette.load_from_file(cassette_file_path)

    assert loaded_cassette.interactions == cassette.interactions


def test_cassette_rejects_an_unknown_format_version(tmp_path):
    cassette_file_path = tmp_path / "future_cassette.json"
    cassette_file_path.write_text(
        '{"cassette_format_version": 99, "interactions": []}', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Unsupported cassette format version"):
        Cassette.load_from_file(cassette_file_path)


def test_requests_match_when_only_volatile_fields_differ():
    recorded_request = build_sample_request()
    replayed_request = build_sample_request()
    replayed_request["id"] = "request-123"
    replayed_request["created_at"] = "2026-12-10T00:00:00Z"
    assert requests_match(recorded_request, replayed_request)


def test_requests_do_not_match_when_the_model_differs():
    recorded_request = build_sample_request()
    different_request = build_sample_request()
    different_request["model"] = "another-model"
    assert not requests_match(recorded_request, different_request)


def test_requests_do_not_match_when_a_message_differs():
    recorded_request = build_sample_request()
    different_request = build_sample_request()
    different_request["messages"] = [{"role": "user", "content": "A different question"}]
    assert not requests_match(recorded_request, different_request)


def test_volatile_fields_are_removed_at_any_depth():
    value = {"usage": {"id": "usage-1", "total_tokens": 12}, "created": 123}
    assert remove_volatile_fields(value) == {"usage": {"total_tokens": 12}}

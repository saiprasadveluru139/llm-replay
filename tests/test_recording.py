"""Tests for the cassette recorder and replayer."""

import pytest

from llm_replay.cassette import Cassette
from llm_replay.recording import CassetteRecorder, CassetteReplayer, NoMatchingInteractionError


def sample_request():
    return {
        "model": "example-model",
        "messages": [{"role": "user", "content": "What is the capital of France?"}],
    }


def fake_provider_send(request):
    return {
        "id": "response-1",
        "choices": [{"message": {"role": "assistant", "content": "Paris"}}],
    }


def test_recorder_records_the_interaction_and_returns_the_live_response():
    cassette = Cassette()
    recorder = CassetteRecorder(fake_provider_send, cassette)

    response = recorder.send(sample_request())

    assert response["choices"][0]["message"]["content"] == "Paris"
    assert len(cassette.interactions) == 1
    assert cassette.interactions[0].request == sample_request()


def test_recorder_scrubs_secrets_before_they_enter_the_cassette():
    cassette = Cassette()
    recorder = CassetteRecorder(fake_provider_send, cassette)
    request_with_secret = sample_request()
    request_with_secret["api_key"] = "sk-ant-abcdefghijklmnopqrstuvwxyz"

    recorder.send(request_with_secret)

    recorded_request = cassette.interactions[0].request
    assert recorded_request["api_key"] == "[REDACTED]"
    serialised_cassette = str(cassette.to_serialisable_dictionary())
    assert "sk-ant-" not in serialised_cassette


def test_replayer_answers_from_the_cassette_despite_volatile_fields():
    cassette = Cassette()
    CassetteRecorder(fake_provider_send, cassette).send(sample_request())

    replayed_request = sample_request()
    replayed_request["request_id"] = "a-brand-new-id"
    response = CassetteReplayer(cassette).send(replayed_request)

    assert response["choices"][0]["message"]["content"] == "Paris"


def test_replayer_raises_a_clear_error_on_a_miss():
    replayer = CassetteReplayer(Cassette())
    with pytest.raises(NoMatchingInteractionError, match="No recorded interaction"):
        replayer.send(sample_request())


def test_streamed_responses_record_and_replay_chunk_by_chunk():
    cassette = Cassette()
    recorder = CassetteRecorder(fake_provider_send, cassette)
    recorded_chunks = [{"delta": "Par"}, {"delta": "is"}, {"delta": "."}]

    returned_chunks = recorder.send_streaming(sample_request(), recorded_chunks)
    assert returned_chunks == recorded_chunks

    replayed_chunks = list(CassetteReplayer(cassette).replay_streamed_response(sample_request()))
    assert replayed_chunks == recorded_chunks


def test_replaying_a_stream_from_a_non_streamed_interaction_raises():
    cassette = Cassette()
    CassetteRecorder(fake_provider_send, cassette).send(sample_request())
    with pytest.raises(NoMatchingInteractionError, match="not a streamed response"):
        list(CassetteReplayer(cassette).replay_streamed_response(sample_request()))


def test_replayer_matches_a_request_that_carried_a_secret_when_it_was_recorded():
    cassette = Cassette()
    request_with_secret = sample_request()
    request_with_secret["api_key"] = "sk-ant-abcdefghijklmnopqrstuvwxyz"
    CassetteRecorder(fake_provider_send, cassette).send(request_with_secret)

    # The same request, still carrying its (different-looking) live secret,
    # must match the scrubbed recording of itself.
    response = CassetteReplayer(cassette).send(request_with_secret)
    assert response["choices"][0]["message"]["content"] == "Paris"

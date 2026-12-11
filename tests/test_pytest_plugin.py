"""Tests for the pytest plugin: fixtures, loaders, and entry-point autoload.

The fixture tests in this file use the fixtures with no ``-p`` flag and
no local conftest registration, so they only pass when pytest really
autoloads the plugin through the installed ``pytest11`` entry point.
The subprocess tests prove the same from a clean directory, the way an
adopter's own test suite would see it.
"""

import subprocess
import sys
import textwrap

import pytest

from llm_replay.cassette import Cassette
from llm_replay.http_transport import (
    HttpTransportRequest,
    HttpTransportResponse,
    RecordingHttpTransport,
)
from llm_replay.pytest_plugin import load_cassette_replayer, load_replaying_http_transport
from llm_replay.recording import CassetteRecorder, NoMatchingInteractionError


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


def save_a_dictionary_cassette(cassette_file_path):
    cassette = Cassette()
    CassetteRecorder(fake_provider_send, cassette).send(sample_request())
    cassette.save_to_file(cassette_file_path)
    return cassette_file_path


def save_an_http_cassette(cassette_file_path):
    class FakeLiveHttpTransport:
        def send_http_request(self, request):
            return HttpTransportResponse(
                status_code=200,
                headers={"Content-Type": "application/json"},
                body={"choices": [{"message": {"content": "Hi there"}}]},
            )

    cassette = Cassette()
    RecordingHttpTransport(FakeLiveHttpTransport(), cassette).send_http_request(
        HttpTransportRequest(
            method="POST",
            url="https://provider.example/v1/chat/completions",
            headers={"Authorization": "Bearer <redacted>"},
            body={"model": "example-model", "messages": [{"role": "user", "content": "Hello"}]},
        )
    )
    cassette.save_to_file(cassette_file_path)
    return cassette_file_path


def test_load_cassette_replayer_answers_from_the_saved_cassette(tmp_path):
    cassette_path = save_a_dictionary_cassette(tmp_path / "chat.json")

    response = load_cassette_replayer(cassette_path).send(sample_request())

    assert response["choices"][0]["message"]["content"] == "Paris"


def test_load_cassette_replayer_raises_a_clear_error_for_a_missing_cassette(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_cassette_replayer(tmp_path / "does_not_exist.json")


def test_load_replaying_http_transport_answers_from_the_saved_cassette(tmp_path):
    cassette_path = save_an_http_cassette(tmp_path / "chat_http.json")

    transport = load_replaying_http_transport(cassette_path)
    response = transport.send_http_request(
        HttpTransportRequest(
            method="POST",
            url="https://provider.example/v1/chat/completions",
            headers={"Authorization": "Bearer <redacted>"},
            body={"model": "example-model", "messages": [{"role": "user", "content": "Hello"}]},
        )
    )

    assert response.status_code == 200
    assert response.body["choices"][0]["message"]["content"] == "Hi there"


def test_llm_replay_cassette_fixture_replays_a_saved_cassette(tmp_path, llm_replay_cassette):
    cassette_path = save_a_dictionary_cassette(tmp_path / "chat.json")

    replayer = llm_replay_cassette(cassette_path)
    response = replayer.send(sample_request())

    assert response["choices"][0]["message"]["content"] == "Paris"


def test_llm_replay_cassette_fixture_replays_a_streamed_response(
    tmp_path, llm_replay_cassette
):
    cassette = Cassette()
    recorded_chunks = [{"delta": "Par"}, {"delta": "is"}]
    CassetteRecorder(fake_provider_send, cassette).send_streaming(
        sample_request(), recorded_chunks
    )
    cassette_path = tmp_path / "streamed.json"
    cassette.save_to_file(cassette_path)

    replayer = llm_replay_cassette(cassette_path)
    replayed_chunks = list(replayer.replay_streamed_response(sample_request()))

    assert replayed_chunks == recorded_chunks


def test_llm_replay_cassette_fixture_raises_on_an_unmatched_request(
    tmp_path, llm_replay_cassette
):
    cassette_path = save_a_dictionary_cassette(tmp_path / "chat.json")
    replayer = llm_replay_cassette(cassette_path)

    unmatched_request = sample_request()
    unmatched_request["model"] = "a-different-model"
    with pytest.raises(NoMatchingInteractionError):
        replayer.send(unmatched_request)


def test_llm_replay_cassette_fixture_fails_the_test_for_a_missing_cassette(
    tmp_path, llm_replay_cassette
):
    with pytest.raises(pytest.fail.Exception) as failure_information:
        llm_replay_cassette(tmp_path / "does_not_exist.json")

    assert "could not load llm-replay cassette" in str(failure_information.value)


def test_llm_replay_http_transport_fixture_replays_a_saved_cassette(
    tmp_path, llm_replay_http_transport
):
    cassette_path = save_an_http_cassette(tmp_path / "chat_http.json")

    transport = llm_replay_http_transport(cassette_path)
    response = transport.send_http_request(
        HttpTransportRequest(
            method="POST",
            url="https://provider.example/v1/chat/completions",
            headers={"Authorization": "Bearer <redacted>"},
            body={"model": "example-model", "messages": [{"role": "user", "content": "Hello"}]},
        )
    )

    assert response.status_code == 200
    assert response.body["choices"][0]["message"]["content"] == "Hi there"


def run_pytest_in_a_temporary_directory(tmp_path, test_file_contents):
    test_file_path = tmp_path / "test_adopter_style.py"
    test_file_path.write_text(textwrap.dedent(test_file_contents), encoding="utf-8")
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", str(test_file_path)],
        capture_output=True,
        text=True,
        cwd=tmp_path,
        timeout=120,
    )


def test_the_plugin_autoloads_through_the_entry_point_in_a_clean_directory(tmp_path):
    cassette_path = save_a_dictionary_cassette(tmp_path / "chat.json")

    completed_process = run_pytest_in_a_temporary_directory(
        tmp_path,
        f"""
        def test_replay_with_only_the_fixture(llm_replay_cassette):
            replayer = llm_replay_cassette({str(cassette_path)!r})
            response = replayer.send({sample_request()!r})
            assert response["choices"][0]["message"]["content"] == "Paris"
        """,
    )

    assert completed_process.returncode == 0, completed_process.stdout + completed_process.stderr


def test_a_missing_cassette_fails_cleanly_in_a_clean_directory(tmp_path):
    completed_process = run_pytest_in_a_temporary_directory(
        tmp_path,
        """
        def test_replay_a_missing_cassette(llm_replay_cassette):
            llm_replay_cassette("no_such_cassette.json")
        """,
    )

    assert completed_process.returncode != 0
    assert "could not load llm-replay cassette" in completed_process.stdout

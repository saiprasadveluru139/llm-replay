"""Tests for HTTP transport interception (record and replay)."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from llm_replay.cassette import Cassette
from llm_replay.http_transport import (
    HttpTransportRequest,
    HttpTransportResponse,
    RecordingHttpTransport,
    ReplayingHttpTransport,
    UrllibHttpTransport,
    parse_server_sent_event_chunks,
)
from llm_replay.recording import CassetteRecorder, NoMatchingInteractionError


def sample_http_request():
    return HttpTransportRequest(
        method="POST",
        url="https://provider.example/v1/chat/completions",
        headers={"Authorization": "Bearer <redacted>", "Content-Type": "application/json"},
        body={"model": "example-model", "messages": [{"role": "user", "content": "Hello"}]},
    )


class FakeHttpTransport:
    """A stand-in live transport that counts how often it was called."""

    def __init__(self):
        self.call_count = 0

    def send_http_request(self, request):
        self.call_count += 1
        return HttpTransportResponse(
            status_code=200,
            headers={"Content-Type": "application/json"},
            body={"id": "response-1", "choices": [{"message": {"content": "Hi there"}}]},
        )


def test_recording_transport_passes_through_and_records_the_exchange():
    cassette = Cassette()
    fake_transport = FakeHttpTransport()
    recording_transport = RecordingHttpTransport(fake_transport, cassette)

    response = recording_transport.send_http_request(sample_http_request())

    assert fake_transport.call_count == 1
    assert response.status_code == 200
    assert response.body["choices"][0]["message"]["content"] == "Hi there"
    assert len(cassette.interactions) == 1
    recorded_request = cassette.interactions[0].request
    assert recorded_request["http_method"] == "POST"
    assert recorded_request["http_url"] == "https://provider.example/v1/chat/completions"
    assert recorded_request["http_body"]["model"] == "example-model"


def test_recording_transport_scrubs_the_authorization_header_before_disk():
    cassette = Cassette()
    RecordingHttpTransport(FakeHttpTransport(), cassette).send_http_request(sample_http_request())

    serialised_cassette = json.dumps(cassette.to_serialisable_dictionary())
    assert "sk-live-test-secret" not in serialised_cassette
    assert cassette.interactions[0].request["http_headers"]["Authorization"] == "[REDACTED]"


def test_replaying_transport_answers_offline_and_never_calls_the_live_transport():
    cassette = Cassette()
    fake_transport = FakeHttpTransport()
    RecordingHttpTransport(fake_transport, cassette).send_http_request(sample_http_request())

    replaying_transport = ReplayingHttpTransport(cassette)
    response = replaying_transport.send_http_request(sample_http_request())

    assert fake_transport.call_count == 1  # only the recording call happened
    assert response.status_code == 200
    assert response.body["choices"][0]["message"]["content"] == "Hi there"


def test_replaying_transport_raises_a_clear_error_on_a_miss():
    replaying_transport = ReplayingHttpTransport(Cassette())
    with pytest.raises(NoMatchingInteractionError, match="No recorded HTTP interaction"):
        replaying_transport.send_http_request(sample_http_request())


def test_replaying_transport_ignores_non_http_interactions():
    cassette = Cassette()
    CassetteRecorder(lambda request: {"ok": True}, cassette).send({"model": "example-model"})
    replaying_transport = ReplayingHttpTransport(cassette)
    with pytest.raises(NoMatchingInteractionError):
        replaying_transport.send_http_request(sample_http_request())


def test_streamed_http_responses_record_and_replay_as_chunks():
    class StreamingFakeTransport:
        def send_http_request(self, request):
            return HttpTransportResponse(
                status_code=200,
                headers={"Content-Type": "text/event-stream"},
                streamed_chunks=[{"delta": "Hi"}, {"delta": " there"}],
            )

    cassette = Cassette()
    RecordingHttpTransport(StreamingFakeTransport(), cassette).send_http_request(
        sample_http_request()
    )

    replayed_response = ReplayingHttpTransport(cassette).send_http_request(sample_http_request())
    assert replayed_response.streamed_chunks == [{"delta": "Hi"}, {"delta": " there"}]
    assert replayed_response.body is None


def test_parse_server_sent_event_chunks_handles_json_done_and_plain_text():
    event_stream_text = (
        'data: {"delta": "P"}\n\n'
        'data: {"delta": "aris"}\n\n'
        "data: a plain note\n\n"
        "data: [DONE]\n\n"
        'data: {"delta": "ignored"}\n\n'
    )
    assert parse_server_sent_event_chunks(event_stream_text) == [
        {"delta": "P"},
        {"delta": "aris"},
        {"data": "a plain note"},
    ]


class FakeProviderRequestHandler(BaseHTTPRequestHandler):
    """A tiny local fake LLM provider: one JSON route, one SSE route."""

    def log_message(self, format, *args):  # keep test output quiet
        pass

    def do_POST(self):
        request_length = int(self.headers.get("Content-Length") or 0)
        request_body = json.loads(self.rfile.read(request_length) or b"{}")
        if self.path == "/v1/stream":
            event_stream_text = (
                'data: {"delta": "Par"}\n\n'
                'data: {"delta": "is"}\n\n'
                "data: [DONE]\n\n"
            )
            encoded_body = event_stream_text.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(encoded_body)))
            self.end_headers()
            self.wfile.write(encoded_body)
            return
        response_body = {
            "id": "response-local-1",
            "model": request_body.get("model"),
            "choices": [{"message": {"role": "assistant", "content": "Paris"}}],
        }
        encoded_body = json.dumps(response_body).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded_body)))
        self.end_headers()
        self.wfile.write(encoded_body)


def test_urllib_transport_records_and_replays_against_a_real_local_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeProviderRequestHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        cassette = Cassette()
        recording_transport = RecordingHttpTransport(UrllibHttpTransport(), cassette)
        json_request = HttpTransportRequest(
            method="POST",
            url=f"{base_url}/v1/chat/completions",
            headers={"Authorization": "Bearer <redacted>"},
            body={"model": "example-model", "messages": [{"role": "user", "content": "Capital?"}]},
        )
        live_response = recording_transport.send_http_request(json_request)
        assert live_response.status_code == 200
        assert live_response.body["choices"][0]["message"]["content"] == "Paris"

        streamed_request = HttpTransportRequest(
            method="POST", url=f"{base_url}/v1/stream", body={"model": "example-model"}
        )
        live_streamed_response = recording_transport.send_http_request(streamed_request)
        assert live_streamed_response.streamed_chunks == [{"delta": "Par"}, {"delta": "is"}]
    finally:
        server.shutdown()
        server.server_close()

    # The server is gone: replay must answer purely from the cassette.
    replaying_transport = ReplayingHttpTransport(cassette)
    replayed_response = replaying_transport.send_http_request(json_request)
    assert replayed_response.body["choices"][0]["message"]["content"] == "Paris"
    replayed_streamed_response = replaying_transport.send_http_request(streamed_request)
    assert replayed_streamed_response.streamed_chunks == [{"delta": "Par"}, {"delta": "is"}]
    serialised_cassette = json.dumps(cassette.to_serialisable_dictionary())
    assert "sk-live-local-secret" not in serialised_cassette

"""Runnable demo: record real HTTP calls, then replay them with no server.

A tiny fake provider runs on a local port (no API key, no external
network). The demo:

1. Records one JSON call and one streamed call through
   ``RecordingHttpTransport`` wrapping the standard-library
   ``UrllibHttpTransport`` — the ``Authorization`` header is scrubbed
   before the cassette is saved.
2. Saves the cassette next to this script as ``demo_http_cassette.json``.
3. Shuts the provider down and replays both calls from the cassette
   alone, through ``ReplayingHttpTransport``.

Run it with:  python examples/record_and_replay_http_demo.py
"""

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from llm_replay.cassette import Cassette
from llm_replay.http_transport import (
    HttpTransportRequest,
    RecordingHttpTransport,
    ReplayingHttpTransport,
    UrllibHttpTransport,
)


class FakeProviderRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_POST(self):
        request_length = int(self.headers.get("Content-Length") or 0)
        request_body = json.loads(self.rfile.read(request_length) or b"{}")
        if self.path == "/v1/stream":
            encoded_body = b'data: {"delta": "Par"}\n\ndata: {"delta": "is"}\n\ndata: [DONE]\n\n'
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(encoded_body)))
            self.end_headers()
            self.wfile.write(encoded_body)
            return
        response_body = {
            "id": "response-demo-http-1",
            "model": request_body.get("model"),
            "choices": [{"message": {"role": "assistant", "content": "Paris"}}],
        }
        encoded_body = json.dumps(response_body).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded_body)))
        self.end_headers()
        self.wfile.write(encoded_body)


def main():
    cassette_file_path = Path(__file__).resolve().parent / "demo_http_cassette.json"
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeProviderRequestHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"

    cassette = Cassette()
    recording_transport = RecordingHttpTransport(UrllibHttpTransport(), cassette)
    chat_request = HttpTransportRequest(
        method="POST",
        url=f"{base_url}/v1/chat/completions",
        headers={"Authorization": "Bearer <redacted>"},
        body={
            "model": "example-model",
            "messages": [{"role": "user", "content": "What is the capital of France?"}],
        },
    )
    live_response = recording_transport.send_http_request(chat_request)
    print("Live response:", live_response.body["choices"][0]["message"]["content"])

    stream_request = HttpTransportRequest(
        method="POST", url=f"{base_url}/v1/stream", body={"model": "example-model"}
    )
    live_streamed_response = recording_transport.send_http_request(stream_request)
    print("Live stream:", "".join(chunk["delta"] for chunk in live_streamed_response.streamed_chunks))

    cassette.save_to_file(cassette_file_path)
    print("Cassette saved to", cassette_file_path)
    print("Secret in cassette file:", "sk-demo" in cassette_file_path.read_text(encoding="utf-8"))

    server.shutdown()
    server.server_close()
    print("Provider shut down; replaying from the cassette alone.")

    replaying_transport = ReplayingHttpTransport(Cassette.load_from_file(cassette_file_path))
    replayed_response = replaying_transport.send_http_request(chat_request)
    print("Replayed response:", replayed_response.body["choices"][0]["message"]["content"])
    replayed_streamed_response = replaying_transport.send_http_request(stream_request)
    print(
        "Replayed stream:",
        "".join(chunk["delta"] for chunk in replayed_streamed_response.streamed_chunks),
    )


if __name__ == "__main__":
    main()

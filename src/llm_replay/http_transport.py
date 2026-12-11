"""HTTP transport interception: record and replay at the HTTP layer.

Version 0.1 asked callers to hand the recorder a callable that sends a
request dictionary. Most real LLM clients, though, talk to a provider over
HTTP. This module works at that layer instead, with no third-party
dependencies:

- A *transport* is any object with a ``send_http_request`` method that
  takes an :class:`HttpTransportRequest` and returns an
  :class:`HttpTransportResponse`.
- :class:`RecordingHttpTransport` wraps another transport, passes every
  request through to it, and records the scrubbed exchange into a cassette.
- :class:`ReplayingHttpTransport` is a transport that answers from a
  cassette and never touches the network.
- :class:`UrllibHttpTransport` is a real transport built on the standard
  library's ``urllib``, so the record/replay loop works end to end with
  nothing to install. Wrapping a different HTTP client is one small class
  with the same ``send_http_request`` method.

Exchanges are stored in the same cassette format version 1. The recorded
request is an envelope — ``http_method``, ``http_url``, ``http_headers``,
``http_body`` — and the response is ``http_status_code``, ``http_headers``,
``http_body``; a streamed (server-sent events) response stores its parsed
chunks under ``streamed_chunks`` instead of ``http_body``. Headers and
bodies pass through the same scrubber as everything else, so an
``Authorization`` header is replaced wholesale before it can reach disk.
Matching reuses the cassette's semantic matching: volatile fields are
ignored at any depth of the envelope, everything else must be equal.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from .cassette import STREAMED_CHUNKS_FIELD_NAME, Cassette, RecordedInteraction
from .matching import requests_match
from .recording import NoMatchingInteractionError
from .scrubbing import scrub_value

HTTP_METHOD_FIELD_NAME = "http_method"
HTTP_URL_FIELD_NAME = "http_url"
HTTP_HEADERS_FIELD_NAME = "http_headers"
HTTP_BODY_FIELD_NAME = "http_body"
HTTP_STATUS_CODE_FIELD_NAME = "http_status_code"


@dataclass
class HttpTransportRequest:
    """One outgoing HTTP request, in transport-neutral form."""

    method: str
    url: str
    headers: dict = field(default_factory=dict)
    body: Any = None

    def to_serialisable_dictionary(self) -> dict:
        return {
            HTTP_METHOD_FIELD_NAME: self.method,
            HTTP_URL_FIELD_NAME: self.url,
            HTTP_HEADERS_FIELD_NAME: dict(self.headers),
            HTTP_BODY_FIELD_NAME: self.body,
        }

    @classmethod
    def from_serialisable_dictionary(cls, serialised_request: dict) -> "HttpTransportRequest":
        return cls(
            method=serialised_request[HTTP_METHOD_FIELD_NAME],
            url=serialised_request[HTTP_URL_FIELD_NAME],
            headers=dict(serialised_request.get(HTTP_HEADERS_FIELD_NAME) or {}),
            body=serialised_request.get(HTTP_BODY_FIELD_NAME),
        )


@dataclass
class HttpTransportResponse:
    """One HTTP response, in transport-neutral form.

    ``streamed_chunks`` is set instead of ``body`` when the provider
    answered with a server-sent events stream; the chunks are the parsed
    JSON payloads of the stream's ``data:`` events, in order.
    """

    status_code: int
    headers: dict = field(default_factory=dict)
    body: Any = None
    streamed_chunks: Any = None

    def to_serialisable_dictionary(self) -> dict:
        serialised_response = {
            HTTP_STATUS_CODE_FIELD_NAME: self.status_code,
            HTTP_HEADERS_FIELD_NAME: dict(self.headers),
        }
        if self.streamed_chunks is not None:
            serialised_response[STREAMED_CHUNKS_FIELD_NAME] = list(self.streamed_chunks)
        else:
            serialised_response[HTTP_BODY_FIELD_NAME] = self.body
        return serialised_response

    @classmethod
    def from_serialisable_dictionary(cls, serialised_response: dict) -> "HttpTransportResponse":
        return cls(
            status_code=serialised_response[HTTP_STATUS_CODE_FIELD_NAME],
            headers=dict(serialised_response.get(HTTP_HEADERS_FIELD_NAME) or {}),
            body=serialised_response.get(HTTP_BODY_FIELD_NAME),
            streamed_chunks=serialised_response.get(STREAMED_CHUNKS_FIELD_NAME),
        )


class RecordingHttpTransport:
    """Wrap a live transport, recording every scrubbed exchange it makes."""

    def __init__(
        self,
        wrapped_transport: Any,
        cassette: Cassette,
        additional_sensitive_field_names: Any = (),
    ) -> None:
        self._wrapped_transport = wrapped_transport
        self.cassette = cassette
        self._additional_sensitive_field_names = tuple(additional_sensitive_field_names)

    def send_http_request(self, request: HttpTransportRequest) -> HttpTransportResponse:
        response = self._wrapped_transport.send_http_request(request)
        self.cassette.append_interaction(
            RecordedInteraction(
                request=scrub_value(
                    request.to_serialisable_dictionary(),
                    self._additional_sensitive_field_names,
                ),
                response=scrub_value(
                    response.to_serialisable_dictionary(),
                    self._additional_sensitive_field_names,
                ),
            )
        )
        return response


class ReplayingHttpTransport:
    """A transport that answers HTTP requests from a cassette, offline."""

    def __init__(self, cassette: Cassette, additional_sensitive_field_names: Any = ()) -> None:
        self._cassette = cassette
        self._additional_sensitive_field_names = tuple(additional_sensitive_field_names)

    def send_http_request(self, request: HttpTransportRequest) -> HttpTransportResponse:
        # Recorded requests were scrubbed before they were stored, so the
        # incoming request is scrubbed the same way before matching —
        # otherwise a request that carried a secret header could never
        # match the scrubbed recording of itself.
        scrubbed_request = scrub_value(
            request.to_serialisable_dictionary(), self._additional_sensitive_field_names
        )
        for interaction in self._cassette.interactions:
            if interaction.request.get(HTTP_URL_FIELD_NAME) is None:
                continue  # not an HTTP-transport interaction
            if requests_match(interaction.request, scrubbed_request):
                return HttpTransportResponse.from_serialisable_dictionary(interaction.response)
        raise NoMatchingInteractionError(
            "No recorded HTTP interaction in the cassette matches this request. "
            "Re-record the cassette against the live provider, or check that "
            "the method, URL, and request body are unchanged."
        )


def parse_server_sent_event_chunks(response_body_text: str) -> list:
    """Parse a server-sent events body into its ordered list of chunks.

    Each ``data:`` event whose payload is JSON becomes that JSON value; a
    ``data: [DONE]`` terminator ends the list and is not itself a chunk;
    a non-JSON payload is kept as ``{"data": <text>}`` so nothing the
    provider sent is silently dropped.
    """
    chunks = []
    for line in response_body_text.splitlines():
        stripped_line = line.strip()
        if not stripped_line.startswith("data:"):
            continue
        payload_text = stripped_line[len("data:") :].strip()
        if payload_text == "[DONE]":
            break
        if not payload_text:
            continue
        try:
            chunks.append(json.loads(payload_text))
        except json.JSONDecodeError:
            chunks.append({"data": payload_text})
    return chunks


class UrllibHttpTransport:
    """A real HTTP transport built on the standard library's ``urllib``.

    JSON request bodies are encoded automatically; JSON responses are
    decoded into dictionaries; a ``text/event-stream`` response is read
    fully and returned as its parsed ``streamed_chunks``. An HTTP error
    status is returned as a normal response (with its body parsed the
    same way), because tests often record error responses on purpose.
    """

    def __init__(self, request_timeout_seconds: float = 60.0) -> None:
        self._request_timeout_seconds = request_timeout_seconds

    def send_http_request(self, request: HttpTransportRequest) -> HttpTransportResponse:
        encoded_body = None
        request_headers = dict(request.headers)
        if request.body is not None:
            encoded_body = json.dumps(request.body).encode("utf-8")
            if not any(header_name.lower() == "content-type" for header_name in request_headers):
                request_headers["Content-Type"] = "application/json"
        urllib_request = urllib.request.Request(
            request.url,
            data=encoded_body,
            headers=request_headers,
            method=request.method.upper(),
        )
        try:
            urllib_response = urllib.request.urlopen(
                urllib_request, timeout=self._request_timeout_seconds
            )
            status_code = urllib_response.status
            response_headers = dict(urllib_response.headers.items())
            response_body_bytes = urllib_response.read()
        except urllib.error.HTTPError as http_error:
            status_code = http_error.code
            response_headers = dict(http_error.headers.items()) if http_error.headers else {}
            response_body_bytes = http_error.read()
        response_body_text = response_body_bytes.decode("utf-8", errors="replace")
        content_type = ""
        for header_name, header_value in response_headers.items():
            if header_name.lower() == "content-type":
                content_type = header_value.lower()
        if "text/event-stream" in content_type:
            return HttpTransportResponse(
                status_code=status_code,
                headers=response_headers,
                streamed_chunks=parse_server_sent_event_chunks(response_body_text),
            )
        parsed_body: Any = response_body_text
        if response_body_text.strip():
            try:
                parsed_body = json.loads(response_body_text)
            except json.JSONDecodeError:
                parsed_body = response_body_text
        return HttpTransportResponse(
            status_code=status_code, headers=response_headers, body=parsed_body
        )

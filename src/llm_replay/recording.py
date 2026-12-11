"""Record interactions into a cassette, and replay a cassette back.

The recorder wraps any callable that sends a request dictionary to a
provider and returns a response dictionary — whatever client or framework
produced that callable. Both the request and the response are scrubbed
before they enter the cassette, so a secret can never reach disk through
this path.

The replayer answers a request from the cassette instead of the network:
it finds the first recorded interaction whose request semantically matches
(see ``matching``) and returns its response. Streamed responses are stored
as a chunk list; ``replay_streamed_response`` yields those chunks back in
order so streaming consumers see the same sequence they saw live.
"""

from __future__ import annotations

from typing import Any, Callable, Iterator

from .cassette import STREAMED_CHUNKS_FIELD_NAME, Cassette, RecordedInteraction
from .matching import requests_match
from .scrubbing import scrub_value


class NoMatchingInteractionError(LookupError):
    """Raised when no recorded interaction matches a replayed request."""


class CassetteRecorder:
    """Wrap a live send callable, recording every interaction it performs."""

    def __init__(
        self,
        send_request_to_provider: Callable[[dict], dict],
        cassette: Cassette,
        additional_sensitive_field_names: Any = (),
    ) -> None:
        self._send_request_to_provider = send_request_to_provider
        self.cassette = cassette
        self._additional_sensitive_field_names = tuple(additional_sensitive_field_names)

    def send(self, request: dict) -> dict:
        """Send ``request`` live, record the scrubbed interaction, return the response."""
        response = self._send_request_to_provider(request)
        self.cassette.append_interaction(
            RecordedInteraction(
                request=scrub_value(request, self._additional_sensitive_field_names),
                response=scrub_value(response, self._additional_sensitive_field_names),
            )
        )
        return response

    def send_streaming(self, request: dict, streamed_chunks: Any) -> list:
        """Record a streamed response from its already-collected chunks.

        ``streamed_chunks`` is the ordered list of chunk dictionaries the
        provider sent. The chunks are scrubbed and stored; the list itself
        is returned unchanged for the caller's own use.
        """
        chunk_list = list(streamed_chunks)
        self.cassette.append_interaction(
            RecordedInteraction(
                request=scrub_value(request, self._additional_sensitive_field_names),
                response={
                    STREAMED_CHUNKS_FIELD_NAME: scrub_value(
                        chunk_list, self._additional_sensitive_field_names
                    )
                },
            )
        )
        return chunk_list


class CassetteReplayer:
    """Answer requests from a cassette instead of calling a provider."""

    def __init__(self, cassette: Cassette, additional_sensitive_field_names: Any = ()) -> None:
        self._cassette = cassette
        self._additional_sensitive_field_names = tuple(additional_sensitive_field_names)

    def _find_matching_interaction(self, request: dict) -> RecordedInteraction:
        # Recorded requests were scrubbed before they were stored, so the
        # incoming request is scrubbed the same way before matching —
        # otherwise a request that carried a secret could never match the
        # scrubbed recording of itself.
        scrubbed_request = scrub_value(request, self._additional_sensitive_field_names)
        for interaction in self._cassette.interactions:
            if requests_match(interaction.request, scrubbed_request):
                return interaction
        raise NoMatchingInteractionError(
            "No recorded interaction in the cassette matches this request. "
            "Re-record the cassette against the live provider, or check that "
            "the request (model, messages, parameters) is unchanged."
        )

    def send(self, request: dict) -> dict:
        """Return the recorded response for ``request`` without any network call."""
        return self._find_matching_interaction(request).response

    def replay_streamed_response(self, request: dict) -> Iterator[dict]:
        """Yield the recorded chunks for ``request`` in their original order."""
        response = self._find_matching_interaction(request).response
        streamed_chunks = response.get(STREAMED_CHUNKS_FIELD_NAME)
        if streamed_chunks is None:
            raise NoMatchingInteractionError(
                "The matching recorded interaction is not a streamed response."
            )
        yield from streamed_chunks

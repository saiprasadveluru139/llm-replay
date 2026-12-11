"""Pytest integration: replay a cassette inside a test, with no network.

Once the package is installed, pytest picks this module up automatically
through the ``pytest11`` entry point, so replaying a recorded cassette in
a test is one fixture away::

    def test_chat_answer(llm_replay_cassette):
        replayer = llm_replay_cassette("tests/cassettes/chat.json")
        response = replayer.send({"model": ..., "messages": [...]})
        assert response["choices"][0]["message"]["content"] == "Paris"

For HTTP-level replay there is a matching fixture::

    def test_chat_answer_over_http(llm_replay_http_transport):
        transport = llm_replay_http_transport("tests/cassettes/chat_http.json")
        response = transport.send_http_request(request)

Both fixtures fail the test with a clear message when the cassette cannot
be read, instead of surfacing a raw file error from inside a fixture.
The same loaders are available without pytest through
:func:`load_cassette_replayer` and :func:`load_replaying_http_transport`,
for tests that build their replay objects in helper code.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import pytest

from .cassette import Cassette
from .http_transport import ReplayingHttpTransport
from .recording import CassetteReplayer


def load_cassette_from_file_or_fail_the_test(cassette_path: str | Path) -> Cassette:
    """Load a cassette, failing the current test clearly if it cannot be read."""
    try:
        return Cassette.load_from_file(cassette_path)
    except (OSError, ValueError) as cassette_loading_error:
        pytest.fail(f"could not load llm-replay cassette {cassette_path}: {cassette_loading_error}")


def load_cassette_replayer(
    cassette_path: str | Path,
    additional_sensitive_field_names: Any = (),
) -> CassetteReplayer:
    """Build a :class:`CassetteReplayer` for the cassette stored at ``cassette_path``."""
    return CassetteReplayer(
        Cassette.load_from_file(cassette_path),
        additional_sensitive_field_names=additional_sensitive_field_names,
    )


def load_replaying_http_transport(
    cassette_path: str | Path,
    additional_sensitive_field_names: Any = (),
) -> ReplayingHttpTransport:
    """Build a :class:`ReplayingHttpTransport` for the cassette at ``cassette_path``."""
    return ReplayingHttpTransport(
        Cassette.load_from_file(cassette_path),
        additional_sensitive_field_names=additional_sensitive_field_names,
    )


@pytest.fixture
def llm_replay_cassette() -> Callable[..., CassetteReplayer]:
    """Fixture: load a cassette file and return its dictionary-level replayer.

    Call it with the cassette path; pass
    ``additional_sensitive_field_names=[...]`` when the project scrubs
    extra field names, so incoming requests are scrubbed the same way
    before matching. The returned replayer's ``send`` and
    ``replay_streamed_response`` answer from the cassette with no
    network call.
    """

    def build_replayer_for_cassette(
        cassette_path: str | Path,
        additional_sensitive_field_names: Any = (),
    ) -> CassetteReplayer:
        cassette = load_cassette_from_file_or_fail_the_test(cassette_path)
        return CassetteReplayer(
            cassette,
            additional_sensitive_field_names=additional_sensitive_field_names,
        )

    return build_replayer_for_cassette


@pytest.fixture
def llm_replay_http_transport() -> Callable[..., ReplayingHttpTransport]:
    """Fixture: load a cassette file and return its HTTP replaying transport.

    Call it with the cassette path; the returned transport answers
    ``send_http_request`` calls from the cassette and never touches the
    network, so a test can hand it to any client that accepts a
    transport.
    """

    def build_transport_for_cassette(
        cassette_path: str | Path,
        additional_sensitive_field_names: Any = (),
    ) -> ReplayingHttpTransport:
        cassette = load_cassette_from_file_or_fail_the_test(cassette_path)
        return ReplayingHttpTransport(
            cassette,
            additional_sensitive_field_names=additional_sensitive_field_names,
        )

    return build_transport_for_cassette

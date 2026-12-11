"""The cassette: a JSON file of recorded LLM request/response interactions.

Cassette format version 1::

    {
      "cassette_format_version": 1,
      "interactions": [
        {
          "request":  { ... the request body sent to the provider ... },
          "response": { ... the response body the provider returned ... }
        },
        {
          "request":  { ... },
          "response": { "streamed_chunks": [ {chunk}, {chunk}, ... ] }
        }
      ]
    }

A streamed response is stored as the ordered list of chunks the provider
sent, under the single field ``streamed_chunks``, so replay can reproduce
the stream exactly. Everything in a cassette has already been scrubbed —
a cassette must never contain a live secret (see ``scrubbing``).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CASSETTE_FORMAT_VERSION = 1
STREAMED_CHUNKS_FIELD_NAME = "streamed_chunks"


@dataclass
class RecordedInteraction:
    """One recorded request and the response it produced."""

    request: dict
    response: dict

    def to_serialisable_dictionary(self) -> dict:
        return {"request": self.request, "response": self.response}

    @classmethod
    def from_serialisable_dictionary(cls, serialised_interaction: dict) -> "RecordedInteraction":
        return cls(
            request=serialised_interaction["request"],
            response=serialised_interaction["response"],
        )


@dataclass
class Cassette:
    """An ordered collection of recorded interactions, loadable from disk."""

    interactions: list = field(default_factory=list)

    def append_interaction(self, interaction: RecordedInteraction) -> None:
        self.interactions.append(interaction)

    def to_serialisable_dictionary(self) -> dict:
        return {
            "cassette_format_version": CASSETTE_FORMAT_VERSION,
            "interactions": [
                interaction.to_serialisable_dictionary() for interaction in self.interactions
            ],
        }

    def save_to_file(self, cassette_file_path: Any) -> None:
        Path(cassette_file_path).write_text(
            json.dumps(self.to_serialisable_dictionary(), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    @classmethod
    def load_from_file(cls, cassette_file_path: Any) -> "Cassette":
        serialised_cassette = json.loads(Path(cassette_file_path).read_text(encoding="utf-8"))
        format_version = serialised_cassette.get("cassette_format_version")
        if format_version != CASSETTE_FORMAT_VERSION:
            raise ValueError(
                f"Unsupported cassette format version {format_version!r} in "
                f"{cassette_file_path}; this version of llm-replay reads "
                f"format version {CASSETTE_FORMAT_VERSION}."
            )
        return cls(
            interactions=[
                RecordedInteraction.from_serialisable_dictionary(serialised_interaction)
                for serialised_interaction in serialised_cassette.get("interactions", [])
            ]
        )

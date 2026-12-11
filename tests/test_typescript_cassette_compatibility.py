"""Cross-language proof: the Python package replays a cassette that the
TypeScript port wrote, in the shared cassette format version 1."""

from pathlib import Path

from llm_replay.cassette import Cassette
from llm_replay.recording import CassetteReplayer

TYPESCRIPT_WRITTEN_CASSETTE_PATH = (
    Path(__file__).resolve().parent.parent
    / "typescript"
    / "tests"
    / "typescript_written_cassette.json"
)


def test_python_replays_a_typescript_written_cassette():
    cassette = Cassette.load_from_file(TYPESCRIPT_WRITTEN_CASSETTE_PATH)
    assert len(cassette.interactions) == 2
    replayer = CassetteReplayer(cassette)
    response = replayer.send(
        {
            "model": "example-model",
            "api_key": "sk-live-secret-value",
            "messages": [
                {"role": "user", "content": "What is the capital of France?"}
            ],
        }
    )
    assert response["choices"][0]["message"]["content"] == "Paris"
    streamed_chunks = list(
        replayer.replay_streamed_response(
            {
                "model": "example-model",
                "stream": True,
                "messages": [{"role": "user", "content": "Spell Paris."}],
            }
        )
    )
    assert [chunk["delta"] for chunk in streamed_chunks] == ["P", "a", "ris"]

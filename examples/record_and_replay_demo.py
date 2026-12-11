"""Runnable demo: record against a fake provider, then replay offline.

The "provider" here is a local function, so the demo needs no API key and
makes no network calls. It shows the whole loop:

1. Record one normal and one streamed interaction (a secret in the request
   is scrubbed before the cassette is saved).
2. Save the cassette next to this script as ``demo_cassette.json``.
3. Replay both interactions from the cassette — the answers come from the
   file, not the provider.

Run it with:  python examples/record_and_replay_demo.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from llm_replay.cassette import Cassette
from llm_replay.recording import CassetteRecorder, CassetteReplayer


def fake_provider_send(request):
    """Stand in for a real provider call; returns a fixed response."""
    return {
        "id": "response-demo-1",
        "model": request["model"],
        "choices": [{"message": {"role": "assistant", "content": "Paris"}}],
    }


def main():
    cassette_file_path = Path(__file__).resolve().parent / "demo_cassette.json"
    cassette = Cassette()
    recorder = CassetteRecorder(fake_provider_send, cassette)

    request = {
        "model": "example-model",
        "api_key": "sk-ant-abcdefghijklmnopqrstuvwxyz",
        "messages": [{"role": "user", "content": "What is the capital of France?"}],
    }
    live_response = recorder.send(request)
    print("Live response:", live_response["choices"][0]["message"]["content"])

    recorder.send_streaming(
        {
            "model": "example-model",
            "messages": [{"role": "user", "content": "Spell Paris."}],
            "stream": True,
        },
        [{"delta": "P"}, {"delta": "a"}, {"delta": "ris"}],
    )

    cassette.save_to_file(cassette_file_path)
    print("Cassette saved to", cassette_file_path)
    print("Secret in cassette file:", "sk-ant-" in cassette_file_path.read_text(encoding="utf-8"))

    replayer = CassetteReplayer(Cassette.load_from_file(cassette_file_path))
    replayed_response = replayer.send(request)
    print("Replayed response:", replayed_response["choices"][0]["message"]["content"])
    streamed_text = "".join(
        chunk["delta"]
        for chunk in replayer.replay_streamed_response(
            {
                "model": "example-model",
                "messages": [{"role": "user", "content": "Spell Paris."}],
                "stream": True,
            }
        )
    )
    print("Replayed stream:", streamed_text)


if __name__ == "__main__":
    main()

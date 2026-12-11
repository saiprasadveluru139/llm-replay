# llm-replay

Record LLM API calls once into a JSON cassette — with secrets scrubbed out
before the file touches disk — then replay the cassette deterministically in
CI. No API key, no cost, no flaky live calls in your test suite.

## Why

Tests that call a live LLM API are slow, expensive, and flaky, and the usual
HTTP record/replay tools do not understand LLM responses: streamed chunks,
tool calls, and volatile fields (response ids, timestamps) that change on
every call and break naive matching. And cassettes recorded naively store
prompts — plus any API keys or personal data inside them — verbatim, so
teams are afraid to commit them.

llm-replay is built around those three problems:

- **Scrub before disk.** Values under sensitive field names (`api_key`,
  `authorization`, `password`, …) are replaced wholesale at any depth, and
  secret-shaped substrings (provider API keys, bearer tokens, JWTs, AWS key
  ids, GitHub tokens) and email addresses are redacted inside strings —
  before the cassette is written. You can add your own field names.
- **Match semantically.** Replay ignores volatile fields (`id`, `created`,
  `request_id`, `system_fingerprint`, …) at any depth; model, messages,
  tools, and parameters must match exactly.
- **Streams stay streams.** A streamed response is stored as its ordered
  chunk list and replayed chunk by chunk, in order.

## Install

```bash
pip install llm-replay
```

This project is not on PyPI yet (the release workflow is in place; the
first upload is pending). Until then, install from GitHub:

```bash
pip install git+https://github.com/saiprasadveluru139/llm-replay
```

## Quickstart

```python
from llm_replay.cassette import Cassette
from llm_replay.recording import CassetteRecorder, CassetteReplayer

def send_to_provider(request):
    ...  # your existing client call; returns the response as a dict

# Record once, against the live provider:
cassette = Cassette()
recorder = CassetteRecorder(send_to_provider, cassette)
response = recorder.send({"model": "example-model", "messages": [...]})
cassette.save_to_file("tests/cassettes/chat.json")

# Replay forever after, in CI, with no key and no network:
replayer = CassetteReplayer(Cassette.load_from_file("tests/cassettes/chat.json"))
response = replayer.send({"model": "example-model", "messages": [...]})
```

Streamed responses: collect the chunks your client yields, pass them to
`recorder.send_streaming(request, chunks)`, and later replay them with
`replayer.replay_streamed_response(request)`, which yields the same chunks
in the same order.

Run the bundled demo (a local fake provider — no key, no network):

```bash
python examples/record_and_replay_demo.py
```

## Commands

- `llm-replay scrub <input> <output> [--redact <field-name> ...]` — write a
  scrubbed copy of a cassette recorded by another tool (or before this
  scrubber existed). The input file is never modified.
- `llm-replay inspect <cassette>` — print the interaction count, how many
  are streamed, and which models appear.

## The cassette format

A cassette is plain JSON, format version 1: an `interactions` list of
`{"request": ..., "response": ...}` pairs. A streamed response is stored as
`{"streamed_chunks": [ ... ]}`. Loading a cassette with an unknown format
version fails with a clear error rather than guessing.

## Honest limitations

- In v0.1 you hand the recorder a callable that sends a request dictionary;
  HTTP-level interception and a pytest fixture are planned next increments.
- Scrubbing is name- and pattern-based. A secret stored under an innocent
  field name with no recognisable shape will not be caught — review
  cassettes before committing them, as you would any test fixture.
- This project is new (first release December 2026) and has no adoption to
  report yet.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports and feature requests
use the GitHub issue templates.

## License

MIT — see [LICENSE](LICENSE).

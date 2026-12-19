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
pip install llm-cassette-replay
```

On PyPI the package is named `llm-cassette-replay` (the name
`llm-replay` was already taken); the GitHub repository, the
`llm_replay` Python package, and the `llm-replay` command keep their
original names. You can also install from GitHub:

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

## Record and replay at the HTTP layer

If your client talks to the provider over HTTP, record at the transport
layer instead — no hand-written send callable. A *transport* is any object
with a `send_http_request(request)` method; wrap a live one to record, and
swap in the replaying one in tests:

```python
from llm_replay.cassette import Cassette
from llm_replay.http_transport import (
    HttpTransportRequest,
    RecordingHttpTransport,
    ReplayingHttpTransport,
    UrllibHttpTransport,
)

cassette = Cassette()
recording_transport = RecordingHttpTransport(UrllibHttpTransport(), cassette)
response = recording_transport.send_http_request(HttpTransportRequest(
    method="POST",
    url="https://provider.example/v1/chat/completions",
    headers={"Authorization": "Bearer ..."},  # scrubbed before disk
    body={"model": "example-model", "messages": [...]},
))
cassette.save_to_file("tests/cassettes/chat_http.json")

# In CI: no network at all.
replaying_transport = ReplayingHttpTransport(
    Cassette.load_from_file("tests/cassettes/chat_http.json")
)
response = replaying_transport.send_http_request(same_request)
```

`UrllibHttpTransport` is a real transport built on the standard library,
so this works with nothing extra installed; a `text/event-stream`
response is stored as its parsed chunks and replayed as chunks. Wrapping
a different HTTP client is one small class with the same method. HTTP
exchanges live in the same cassette format: the request is stored as an
envelope (`http_method`, `http_url`, `http_headers`, `http_body`) and
matched with the same semantic rules.

Run the HTTP demo (records against a local fake provider, shuts it down,
then replays from the cassette alone):

```bash
python examples/record_and_replay_http_demo.py
```

## Use it from pytest

Installing the package registers a pytest plugin automatically — no
`conftest.py` wiring. Two fixtures cover the two replay levels:

```python
def test_chat_answer(llm_replay_cassette):
    replayer = llm_replay_cassette("tests/cassettes/chat.json")
    response = replayer.send({"model": "example-model", "messages": [...]})
    assert response["choices"][0]["message"]["content"] == "Paris"


def test_chat_answer_over_http(llm_replay_http_transport):
    transport = llm_replay_http_transport("tests/cassettes/chat_http.json")
    response = transport.send_http_request(request)  # never touches the network
    assert response.status_code == 200
```

A cassette that cannot be loaded fails the test with a clear message
naming the file, instead of a raw file error from inside the fixture.
The same loaders work outside pytest, from
`llm_replay.pytest_plugin`: `load_cassette_replayer(path)` and
`load_replaying_http_transport(path)`.

## Use it from TypeScript

The `typescript/` folder holds a TypeScript port of the record/replay
core — the scrubber, semantic matching, the cassette reader/writer, and
`CassetteRecorder` / `CassetteReplayer` with streamed replay. It shares
cassette format version 1 with the Python package, byte for byte: a
cassette recorded in one language replays in the other, and both
directions are covered by tests in this repository. It is not on npm
yet; build it from the `typescript/` folder (`npm install`, then
`npm run build`). See [typescript/README.md](typescript/README.md).

## Commands

- `llm-replay scrub <input> <output> [--redact <field-name> ...]` — write a
  scrubbed copy of a cassette recorded by another tool (or before this
  scrubber existed). The input file is never modified.
- `llm-replay inspect <cassette>` — print the interaction count, how many
  are streamed, and which models appear.

## Stability (1.0)

Version 1.0 declares the stable surface: cassette format version 1,
the Python recorder/replayer, scrubber and HTTP transports, the
`scrub`/`inspect` commands, the two pytest fixtures, and the
TypeScript core in `typescript/`. An incompatible cassette format
would be a new format version, not a silent change to version 1.

## The cassette format

A cassette is plain JSON, format version 1: an `interactions` list of
`{"request": ..., "response": ...}` pairs. A streamed response is stored as
`{"streamed_chunks": [ ... ]}`. Loading a cassette with an unknown format
version fails with a clear error rather than guessing.

## Honest limitations

- HTTP interception wraps transports with a `send_http_request` method;
  the bundled transport uses the standard library's `urllib`. Adapters
  for third-party HTTP clients are planned next increments; the
  TypeScript port (in `typescript/`) covers the dictionary-level
  core; its HTTP transport and test-framework helpers are planned.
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

# Changelog

All notable changes to llm-replay are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/) and the project uses
semantic versioning.

## [1.0.1] - 2026-12-19

### Changed

- **PyPI package name** — the distribution is now published on PyPI as
  `llm-cassette-replay`, because the name `llm-replay` was too similar
  to an existing PyPI project. The GitHub repository, the `llm_replay`
  Python package, and the `llm-replay` command are unchanged. No
  behaviour change from 1.0.0.

## [1.0.0] - 2026-12-11

First stable release. No behaviour change from 0.4.1 — this release
declares the 1.x surface stable:

### Stable surface

- **Cassette format version 1** — the JSON shape (`interactions` of
  request/response pairs, streamed responses as ordered chunk lists,
  HTTP exchanges as envelopes) will not change incompatibly in 1.x;
  a future incompatible format will be a new format version, and
  loading an unknown version keeps failing with a clear error.
- **Python API** — `Cassette`, `CassetteRecorder`, `CassetteReplayer`,
  the scrubber, the HTTP transports (`RecordingHttpTransport`,
  `ReplayingHttpTransport`, `UrllibHttpTransport`), and the
  `llm-replay scrub` / `llm-replay inspect` commands.
- **Pytest fixtures** — `llm_replay_cassette` and
  `llm_replay_http_transport`, registered through the `pytest11`
  entry point.
- **TypeScript core** — the `typescript/` port's scrubber, semantic
  matching, cassette reader/writer, and `CassetteRecorder` /
  `CassetteReplayer`, sharing cassette format version 1 with Python
  (cross-language replay is covered by tests in both directions).

### Known limitations (unchanged from 0.4.x)

- The TypeScript port covers the dictionary-level core only: no HTTP
  transport interception or Vitest/Jest helpers yet.
- Neither registry publication is complete: the Python package's PyPI
  publish is still blocked on the pending trusted publisher, and the
  TypeScript package is not on npm yet.

## [0.4.1] - 2026-12-11

Patch release: a CI-only test fix, no behaviour change.

### Fixed

- The TypeScript cross-language test loaded the Python demo cassette
  from `examples/`, which is a generated, gitignored file — so the
  test passed locally but failed in a clean CI checkout. It now loads
  a committed copy of that Python-written cassette
  (`typescript/tests/python_written_cassette.json`). Verified from a
  clean clone: TypeScript 11/11 and Python 42/42.

## [0.4.0] - 2026-12-11

TypeScript port: the same cassette format, a second language.

### Added

- A TypeScript port of the record/replay core in `typescript/`
  (npm package name `llm-replay`, not yet published to npm): the
  scrubber, semantic matching, the cassette reader/writer, and
  `CassetteRecorder` / `CassetteReplayer` with streamed-response
  replay — all following exactly the Python package's rules, with full
  descriptive names throughout.
- Cross-language compatibility, proven in both directions by tests:
  the TypeScript tests replay the Python package's bundled demo
  cassette, and a new Python test replays a cassette the TypeScript
  port wrote (`typescript/tests/typescript_written_cassette.json`).
  Cassette format version 1 is unchanged.
- A runnable TypeScript demo (`npm run demo` in `typescript/`) and a
  TypeScript CI job in the tests workflow.
- A Python test count of 42 (one new cross-language test) and a
  TypeScript suite of 11 tests, both green.

### Known limitations

- The TypeScript port covers the dictionary-level core only: HTTP
  transport interception and test-framework helpers (Vitest/Jest) are
  planned next increments; the Python package's HTTP transport and
  pytest fixtures have no TypeScript counterpart yet.
- Neither registry publication is complete: the Python package's PyPI
  publish is still blocked on the pending trusted publisher, and the
  TypeScript package is not on npm yet.

## [0.3.0] - 2026-12-10

Pytest integration: replay a cassette from a fixture, with no wiring.

### Added

- A pytest plugin registered through the `pytest11` entry point, so
  installing the package is all the setup there is — no `conftest.py`
  registration and no `-p` flag.
- `llm_replay_cassette` fixture: call it with a cassette path and get a
  `CassetteReplayer` (`send` and `replay_streamed_response` included);
  `additional_sensitive_field_names` is passed through so incoming
  requests are scrubbed exactly as they were at recording time.
- `llm_replay_http_transport` fixture: call it with a cassette path and
  get a `ReplayingHttpTransport` for HTTP-level replay.
- Plain loaders for non-fixture code, in `llm_replay.pytest_plugin`:
  `load_cassette_replayer` and `load_replaying_http_transport`. They are
  deliberately not exported from the package root, so importing
  `llm_replay` as a library never requires pytest to be installed.
- A cassette that cannot be loaded fails the test with a clear message
  naming the file. Verified by subprocess tests that run pytest in a
  clean directory and rely only on entry-point autoload.

## [0.2.0] - 2026-12-10

HTTP transport interception: record and replay real HTTP exchanges.

### Added

- `http_transport` module with a transport-neutral request/response pair
  (`HttpTransportRequest`, `HttpTransportResponse`). A transport is any
  object with a `send_http_request` method.
- `RecordingHttpTransport`: wraps a live transport, passes requests
  through, and records the scrubbed exchange into the cassette — the
  `Authorization` header is replaced wholesale before anything is stored.
- `ReplayingHttpTransport`: answers requests from a cassette with the
  same semantic matching as dictionary replay, and never touches the
  network; non-HTTP interactions in a mixed cassette are skipped.
- `UrllibHttpTransport`: a real transport on the standard library's
  `urllib` (no new dependencies). JSON bodies are encoded/decoded
  automatically, HTTP error statuses are returned as normal responses so
  error cases can be recorded, and a `text/event-stream` response is
  parsed into its ordered chunks (`parse_server_sent_event_chunks`;
  a `data: [DONE]` terminator ends the stream and is not a chunk).
- HTTP exchanges use cassette format version 1 unchanged: the request is
  an envelope (`http_method`, `http_url`, `http_headers`, `http_body`),
  the response an envelope (`http_status_code`, `http_headers`,
  `http_body` or `streamed_chunks`).
- A runnable HTTP demo (`examples/record_and_replay_http_demo.py`) that
  records against a local fake provider, shuts it down, and replays both
  a JSON and a streamed call from the cassette alone.

### Known limitations

- Adapters for third-party HTTP clients (httpx, requests) are not
  bundled yet; wrapping one is a single `send_http_request` method.
  A pytest fixture is the next planned increment.

## [0.1.0] - 2026-12-10

First release: the Python core of the record/replay loop.

### Added

- Cassette format version 1: a JSON file of request/response interactions;
  streamed responses are stored as their ordered chunk list under
  `streamed_chunks`. Loading a cassette with an unknown format version
  fails with a clear error.
- Secret and PII scrubbing that runs before anything is stored: values
  under sensitive field names (API keys, tokens, passwords, authorization
  headers — matched case-insensitively, at any depth) are replaced
  wholesale, and secret-shaped substrings (provider API keys, bearer
  tokens, JWTs, AWS key ids, GitHub tokens) and email addresses are
  redacted inside strings. Callers can add project-specific field names.
- Semantic request matching: volatile fields (ids, timestamps, request
  fingerprints) are ignored at any depth; model, messages, tools, and
  parameters must match exactly.
- `CassetteRecorder`, which wraps any send-a-request-dictionary callable
  and records scrubbed interactions, including a `send_streaming` path for
  chunked responses.
- `CassetteReplayer`, which answers requests from a cassette with no
  network call and replays streamed responses chunk by chunk. Incoming
  requests are scrubbed before matching, so a request that carried a
  secret still matches its own scrubbed recording.
- Command line interface: `llm-replay scrub` writes a scrubbed copy of an
  existing cassette (the original is untouched; `--redact <name>` adds
  field names), and `llm-replay inspect` summarises a cassette.
- A runnable demo (`examples/record_and_replay_demo.py`) that records
  against a local fake provider and replays offline.

### Known limitations

- No provider transport adapters yet: in 0.1 you hand the recorder a
  callable that sends a request dictionary. HTTP-level interception and a
  pytest fixture are planned next increments.
- Scrubbing is name- and pattern-based; a secret stored under an innocent
  field name with no recognisable shape will not be caught. Review
  cassettes before committing them.

# Changelog

All notable changes to llm-replay are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/) and the project uses
semantic versioning.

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

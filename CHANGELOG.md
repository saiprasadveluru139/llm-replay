# Changelog

All notable changes to llm-replay are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/) and the project uses
semantic versioning.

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

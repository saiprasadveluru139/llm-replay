# llm-replay

Record LLM API calls once into a JSON cassette — with secrets scrubbed out
before the file touches disk — then replay the cassette deterministically in
CI. No API key, no cost, no flaky live calls in your test suite.

Status: early release (v0.1.0). The Python core — cassette format, scrubber,
semantic matcher, recorder, and replayer (including streamed responses) — is
in place. Provider transport adapters and a pytest fixture follow in later
versions; see the changelog.

## Why

Tests that call a live LLM API are slow, expensive, and flaky, and the usual
HTTP record/replay tools do not understand LLM responses: streamed chunks,
tool-call sequences, and volatile fields (ids, timestamps) that change on
every call. And cassettes recorded naively store prompts — and any API keys
or personal data inside them — verbatim, so teams are afraid to commit them.

llm-replay is built around those three problems: scrub before disk, match
semantically, and store streamed responses as the chunk sequence they were.

## Install

```bash
pip install llm-replay
```

(Until the first PyPI release is published, install from GitHub:
`pip install git+https://github.com/saiprasadveluru139/llm-replay`.)

## License

MIT — see [LICENSE](LICENSE).

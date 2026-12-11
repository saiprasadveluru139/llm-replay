# llm-replay for TypeScript

The TypeScript port of llm-replay: record LLM API calls once into a
secret-scrubbed JSON cassette, then replay the cassette deterministically
in tests and CI — no API key, no cost, no flaky live calls.

The port shares **cassette format version 1** with the Python package in
the repository root, byte for byte: a cassette recorded with the Python
package replays with this one, and a cassette recorded here replays with
the Python package. Both directions are covered by tests in this
repository (the TypeScript tests replay the Python demo cassette; the
Python tests replay a TypeScript-written cassette).

## Install

This package is not on npm yet. Until then, build it from this folder:

```bash
npm install
npm run build
```

## Quickstart

```typescript
import { Cassette, CassetteRecorder, CassetteReplayer } from "llm-replay";

async function sendToProvider(request: object): Promise<object> {
  // your existing client call; returns the response as an object
}

// Record once, against the live provider:
const cassette = new Cassette();
const recorder = new CassetteRecorder(sendToProvider, cassette);
const response = await recorder.send({
  model: "example-model",
  messages: [{ role: "user", content: "What is the capital of France?" }],
});
cassette.saveToFile("tests/cassettes/chat.json");

// Replay forever after, in CI, with no key and no network:
const replayer = new CassetteReplayer(
  Cassette.loadFromFile("tests/cassettes/chat.json"),
);
const replayedResponse = replayer.send({
  model: "example-model",
  messages: [{ role: "user", content: "What is the capital of France?" }],
});
```

Streamed responses: collect the chunks your client receives, pass them
to `recorder.sendStreaming(request, chunks)`, and later replay them with
`replayer.replayStreamedResponse(request)`, which returns the same
chunks in the same order.

The same scrub-before-disk and semantic-matching rules as the Python
package apply: values under sensitive field names are replaced wholesale
at any depth, secret-shaped substrings and email addresses are redacted
inside strings, and replay matching ignores volatile fields (ids,
timestamps, fingerprints) at any depth.

Run the demo (a local fake provider — no key, no network):

```bash
npm run demo
```

Run the tests:

```bash
npm test
```

## Honest limitations

- The TypeScript port covers the dictionary-level record/replay core.
  The HTTP-transport interception and the pytest fixtures exist in the
  Python package; a fetch-transport wrapper and a Vitest/Jest helper for
  TypeScript are planned next increments.
- Scrubbing is name- and pattern-based, exactly as in the Python
  package. Review cassettes before committing them.
- This project is new (first release December 2026) and has no adoption
  to report yet.

## License

MIT — see [../LICENSE](../LICENSE).

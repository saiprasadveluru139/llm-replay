import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, test } from "node:test";

import { Cassette } from "../src/cassette";
import {
  CassetteRecorder,
  CassetteReplayer,
  NoMatchingInteractionError,
} from "../src/recording";
import type { JsonObject } from "../src/scrubbing";

const chatRequest: JsonObject = {
  model: "example-model",
  messages: [{ role: "user", content: "What is the capital of France?" }],
};
const chatResponse: JsonObject = {
  model: "example-model",
  choices: [{ message: { role: "assistant", content: "Paris" } }],
};

describe("cassette and recording", () => {
  test("records a scrubbed interaction and replays it offline", async () => {
    const cassette = new Cassette();
    const recorder = new CassetteRecorder(() => chatResponse, cassette);
    const requestWithSecret: JsonObject = { ...chatRequest, api_key: "<redacted>" };
    const liveResponse = await recorder.send(requestWithSecret);
    assert.deepEqual(liveResponse, chatResponse);
    const savedCassetteText = JSON.stringify(cassette.toSerialisableObject());
    assert.ok(!savedCassetteText.includes("sk-live-secret-value"));

    const replayer = new CassetteReplayer(cassette);
    assert.deepEqual(replayer.send(requestWithSecret), chatResponse);
  });

  test("replays streamed chunks in their original order", () => {
    const cassette = new Cassette();
    const recorder = new CassetteRecorder(() => chatResponse, cassette);
    const streamedRequest: JsonObject = { ...chatRequest, stream: true };
    recorder.sendStreaming(streamedRequest, [
      { delta: "P" },
      { delta: "a" },
      { delta: "ris" },
    ]);
    const replayer = new CassetteReplayer(cassette);
    assert.deepEqual(replayer.replayStreamedResponse(streamedRequest), [
      { delta: "P" },
      { delta: "a" },
      { delta: "ris" },
    ]);
    assert.throws(() => replayer.replayStreamedResponse(chatRequest), NoMatchingInteractionError);
  });

  test("throws a clear error when no interaction matches", async () => {
    const replayer = new CassetteReplayer(new Cassette());
    assert.throws(() => replayer.send(chatRequest), NoMatchingInteractionError);
  });

  test("saves and loads a cassette file, rejecting an unknown format version", () => {
    const temporaryDirectory = mkdtempSync(join(tmpdir(), "llm-replay-typescript-"));
    const cassetteFilePath = join(temporaryDirectory, "cassette.json");
    const cassette = new Cassette([{ request: chatRequest, response: chatResponse }]);
    cassette.saveToFile(cassetteFilePath);
    const loadedCassette = Cassette.loadFromFile(cassetteFilePath);
    assert.deepEqual(new CassetteReplayer(loadedCassette).send(chatRequest), chatResponse);

    const serialisedCassette = JSON.parse(readFileSync(cassetteFilePath, "utf-8")) as JsonObject;
    serialisedCassette["cassette_format_version"] = 99;
    writeFileSync(cassetteFilePath, JSON.stringify(serialisedCassette));
    assert.throws(() => Cassette.loadFromFile(cassetteFilePath), /Unsupported cassette format version 99/);
  });

  test("replays the Python package's bundled demo cassette unchanged", () => {
    // Cross-language proof: this file was written by the Python package's
    // demo, in cassette format version 1, and must replay as-is.
    // The fixture is a copy of the Python package's demo cassette,
    // committed under typescript/tests/ because the original under
    // examples/ is a generated file that is not in version control.
    const pythonDemoCassettePath = join(
      __dirname,
      "..",
      "..",
      "tests",
      "python_written_cassette.json",
    );
    const replayer = new CassetteReplayer(Cassette.loadFromFile(pythonDemoCassettePath));
    const response = replayer.send({
      model: "example-model",
      api_key: "<redacted>",
      messages: [{ role: "user", content: "What is the capital of France?" }],
    });
    const choices = response["choices"] as JsonObject[];
    const message = choices[0]["message"] as JsonObject;
    assert.equal(message["content"], "Paris");
    const streamedChunks = replayer.replayStreamedResponse({
      model: "example-model",
      stream: true,
      messages: [{ role: "user", content: "Spell Paris." }],
    });
    assert.deepEqual(
      streamedChunks.map((chunk) => chunk["delta"]),
      ["P", "a", "ris"],
    );
  });
});

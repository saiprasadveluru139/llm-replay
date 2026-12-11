/**
 * Runnable TypeScript demo: record against a local fake provider, then
 * replay from the cassette alone — no key, no network.
 *
 * Run with: npm run demo
 */

import { Cassette } from "../src/cassette";
import { CassetteRecorder, CassetteReplayer } from "../src/recording";
import type { JsonObject } from "../src/scrubbing";

async function main(): Promise<void> {
  const sendToFakeProvider = (request: JsonObject): JsonObject => ({
    model: request["model"] as string,
    choices: [{ message: { role: "assistant", content: "Paris" } }],
  });

  const cassette = new Cassette();
  const recorder = new CassetteRecorder(sendToFakeProvider, cassette);
  const request: JsonObject = {
    model: "example-model",
    api_key: "<redacted>",
    messages: [{ role: "user", content: "What is the capital of France?" }],
  };
  await recorder.send(request);
  console.log("Recorded one interaction; the cassette holds no secret:");
  console.log(JSON.stringify(cassette.toSerialisableObject(), null, 2));

  const replayer = new CassetteReplayer(cassette);
  const replayedResponse = replayer.send(request);
  const choices = replayedResponse["choices"] as JsonObject[];
  const message = choices[0]["message"] as JsonObject;
  console.log(`Replayed offline, answer: ${message["content"] as string}`);
}

void main();

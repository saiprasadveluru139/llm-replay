import assert from "node:assert/strict";
import { describe, test } from "node:test";

import { removeVolatileFields, requestsMatch } from "../src/matching";
import { REDACTED_PLACEHOLDER, scrubValue } from "../src/scrubbing";
import type { JsonObject } from "../src/scrubbing";

describe("scrubbing", () => {
  test("replaces values under sensitive field names at any depth", () => {
    const scrubbedValue = scrubValue({
      model: "example-model",
      api_key: "<redacted>",
      nested: { Authorization: "Bearer <redacted>", note: "keep me" },
    }) as JsonObject;
    assert.equal(scrubbedValue["api_key"], REDACTED_PLACEHOLDER);
    const nested = scrubbedValue["nested"] as JsonObject;
    assert.equal(nested["Authorization"], REDACTED_PLACEHOLDER);
    assert.equal(nested["note"], "keep me");
  });

  test("redacts secret-shaped substrings and emails inside strings", () => {
    const scrubbedValue = scrubValue({
      message: "key sk-proj-abcdefghijklmnopqrstuvwxyz and mail person@example.com",
    }) as JsonObject;
    const message = scrubbedValue["message"] as string;
    assert.ok(!message.includes("sk-proj-"));
    assert.ok(!message.includes("person@example.com"));
    assert.ok(message.includes(REDACTED_PLACEHOLDER));
  });

  test("honours caller-added sensitive field names and never mutates the input", () => {
    const originalValue: JsonObject = { project_token: "value-to-hide" };
    const scrubbedValue = scrubValue(originalValue, ["project_token"]) as JsonObject;
    assert.equal(scrubbedValue["project_token"], REDACTED_PLACEHOLDER);
    assert.equal(originalValue["project_token"], "value-to-hide");
  });
});

describe("matching", () => {
  test("ignores volatile fields at any depth", () => {
    const recordedRequest: JsonObject = {
      model: "example-model",
      id: "request-1",
      messages: [{ role: "user", content: "Hello", created_at: 100 }],
    };
    const replayedRequest: JsonObject = {
      model: "example-model",
      id: "request-2",
      messages: [{ role: "user", content: "Hello", created_at: 200 }],
    };
    assert.equal(requestsMatch(recordedRequest, replayedRequest), true);
  });

  test("rejects requests that differ in a meaningful field", () => {
    assert.equal(
      requestsMatch({ model: "example-model" }, { model: "other-model" }),
      false,
    );
  });

  test("removeVolatileFields keeps meaningful fields", () => {
    const cleanedValue = removeVolatileFields({
      model: "example-model",
      timestamp: 123,
    }) as JsonObject;
    assert.deepEqual(cleanedValue, { model: "example-model" });
  });
});

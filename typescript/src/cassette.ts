/**
 * The cassette: a JSON file of recorded LLM request/response interactions.
 *
 * This is cassette format version 1, shared byte-for-byte with the Python
 * package: a cassette written by one implementation is read by the other.
 * A streamed response is stored as the ordered list of chunks the
 * provider sent, under the single field `streamed_chunks`. Everything in
 * a cassette has already been scrubbed — a cassette must never contain a
 * live secret (see `scrubbing`).
 */

import { readFileSync, writeFileSync } from "node:fs";

import type { JsonObject, JsonValue } from "./scrubbing";

export const CASSETTE_FORMAT_VERSION = 1;
export const STREAMED_CHUNKS_FIELD_NAME = "streamed_chunks";

/** One recorded request and the response it produced. */
export interface RecordedInteraction {
  request: JsonObject;
  response: JsonObject;
}

/** An ordered collection of recorded interactions, loadable from disk. */
export class Cassette {
  readonly interactions: RecordedInteraction[];

  constructor(interactions: RecordedInteraction[] = []) {
    this.interactions = interactions;
  }

  appendInteraction(interaction: RecordedInteraction): void {
    this.interactions.push(interaction);
  }

  toSerialisableObject(): JsonObject {
    return {
      cassette_format_version: CASSETTE_FORMAT_VERSION,
      interactions: this.interactions.map((interaction) => ({
        request: interaction.request,
        response: interaction.response,
      })),
    };
  }

  saveToFile(cassetteFilePath: string): void {
    writeFileSync(
      cassetteFilePath,
      `${JSON.stringify(this.toSerialisableObject(), null, 2)}\n`,
      "utf-8",
    );
  }

  static loadFromFile(cassetteFilePath: string): Cassette {
    const serialisedCassette = JSON.parse(
      readFileSync(cassetteFilePath, "utf-8"),
    ) as JsonObject;
    return Cassette.fromSerialisableObject(serialisedCassette, cassetteFilePath);
  }

  static fromSerialisableObject(
    serialisedCassette: JsonObject,
    cassetteFileDescription = "the supplied cassette",
  ): Cassette {
    const formatVersion = serialisedCassette["cassette_format_version"];
    if (formatVersion !== CASSETTE_FORMAT_VERSION) {
      throw new Error(
        `Unsupported cassette format version ${JSON.stringify(formatVersion)} in ` +
          `${cassetteFileDescription}; this version of llm-replay reads ` +
          `format version ${CASSETTE_FORMAT_VERSION}.`,
      );
    }
    const serialisedInteractions =
      (serialisedCassette["interactions"] as JsonValue[] | undefined) ?? [];
    return new Cassette(
      serialisedInteractions.map((serialisedInteraction) => {
        const interactionObject = serialisedInteraction as JsonObject;
        return {
          request: interactionObject["request"] as JsonObject,
          response: interactionObject["response"] as JsonObject,
        };
      }),
    );
  }
}

/**
 * Record interactions into a cassette, and replay a cassette back.
 *
 * The TypeScript counterpart of the Python package's recording module,
 * with the same behaviour: the recorder wraps any function that sends a
 * request object to a provider and returns a response object, scrubbing
 * both before they enter the cassette; the replayer answers a request
 * from the cassette instead of the network, scrubbing the incoming
 * request the same way before matching, and replays streamed responses
 * chunk by chunk in their original order.
 */

import { Cassette, STREAMED_CHUNKS_FIELD_NAME } from "./cassette";
import type { RecordedInteraction } from "./cassette";
import { requestsMatch } from "./matching";
import { scrubValue } from "./scrubbing";
import type { JsonObject } from "./scrubbing";

/** Raised when no recorded interaction matches a replayed request. */
export class NoMatchingInteractionError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "NoMatchingInteractionError";
  }
}

export type SendRequestToProvider = (
  request: JsonObject,
) => Promise<JsonObject> | JsonObject;

/** Wrap a live send function, recording every interaction it performs. */
export class CassetteRecorder {
  readonly cassette: Cassette;
  private readonly sendRequestToProvider: SendRequestToProvider;
  private readonly additionalSensitiveFieldNames: readonly string[];

  constructor(
    sendRequestToProvider: SendRequestToProvider,
    cassette: Cassette,
    additionalSensitiveFieldNames: readonly string[] = [],
  ) {
    this.sendRequestToProvider = sendRequestToProvider;
    this.cassette = cassette;
    this.additionalSensitiveFieldNames = additionalSensitiveFieldNames;
  }

  /** Send `request` live, record the scrubbed interaction, return the response. */
  async send(request: JsonObject): Promise<JsonObject> {
    const response = await this.sendRequestToProvider(request);
    this.cassette.appendInteraction({
      request: scrubValue(request, this.additionalSensitiveFieldNames) as JsonObject,
      response: scrubValue(response, this.additionalSensitiveFieldNames) as JsonObject,
    });
    return response;
  }

  /**
   * Record a streamed response from its already-collected chunks. The
   * chunks are scrubbed and stored; the list itself is returned unchanged
   * for the caller's own use.
   */
  sendStreaming(request: JsonObject, streamedChunks: readonly JsonObject[]): JsonObject[] {
    const chunkList = [...streamedChunks];
    this.cassette.appendInteraction({
      request: scrubValue(request, this.additionalSensitiveFieldNames) as JsonObject,
      response: {
        [STREAMED_CHUNKS_FIELD_NAME]: scrubValue(
          chunkList,
          this.additionalSensitiveFieldNames,
        ) as JsonObject[],
      },
    });
    return chunkList;
  }
}

/** Answer requests from a cassette instead of calling a provider. */
export class CassetteReplayer {
  private readonly cassette: Cassette;
  private readonly additionalSensitiveFieldNames: readonly string[];

  constructor(cassette: Cassette, additionalSensitiveFieldNames: readonly string[] = []) {
    this.cassette = cassette;
    this.additionalSensitiveFieldNames = additionalSensitiveFieldNames;
  }

  private findMatchingInteraction(request: JsonObject): RecordedInteraction {
    // Recorded requests were scrubbed before they were stored, so the
    // incoming request is scrubbed the same way before matching —
    // otherwise a request that carried a secret could never match the
    // scrubbed recording of itself.
    const scrubbedRequest = scrubValue(
      request,
      this.additionalSensitiveFieldNames,
    ) as JsonObject;
    for (const interaction of this.cassette.interactions) {
      if (requestsMatch(interaction.request, scrubbedRequest)) {
        return interaction;
      }
    }
    throw new NoMatchingInteractionError(
      "No recorded interaction in the cassette matches this request. " +
        "Re-record the cassette against the live provider, or check that " +
        "the request (model, messages, parameters) is unchanged.",
    );
  }

  /** Return the recorded response for `request` without any network call. */
  send(request: JsonObject): JsonObject {
    return this.findMatchingInteraction(request).response;
  }

  /** Return the recorded chunks for `request` in their original order. */
  replayStreamedResponse(request: JsonObject): JsonObject[] {
    const response = this.findMatchingInteraction(request).response;
    const streamedChunks = response[STREAMED_CHUNKS_FIELD_NAME] as
      | JsonObject[]
      | undefined;
    if (streamedChunks === undefined) {
      throw new NoMatchingInteractionError(
        "The matching recorded interaction is not a streamed response.",
      );
    }
    return streamedChunks;
  }
}

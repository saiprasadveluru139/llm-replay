/**
 * llm-replay (TypeScript): record LLM API calls once into secret-scrubbed
 * cassettes and replay them deterministically in CI. Cassettes use format
 * version 1, shared with the Python package — record in one language,
 * replay in the other.
 */

export {
  CASSETTE_FORMAT_VERSION,
  STREAMED_CHUNKS_FIELD_NAME,
  Cassette,
} from "./cassette";
export type { RecordedInteraction } from "./cassette";
export {
  VOLATILE_FIELD_NAMES,
  removeVolatileFields,
  requestsMatch,
} from "./matching";
export {
  CassetteRecorder,
  CassetteReplayer,
  NoMatchingInteractionError,
} from "./recording";
export type { SendRequestToProvider } from "./recording";
export {
  REDACTED_PLACEHOLDER,
  SENSITIVE_FIELD_NAMES,
  scrubStringValue,
  scrubValue,
} from "./scrubbing";
export type { JsonObject, JsonValue } from "./scrubbing";

/**
 * Semantic request matching: decide whether two requests are "the same".
 *
 * The TypeScript counterpart of the Python package's matching module,
 * with the same volatile field list: a canonical form of each request is
 * compared with volatile fields removed at any depth. Everything else —
 * model, messages, tool definitions, parameters — must be exactly equal.
 */

import type { JsonValue } from "./scrubbing";

export const VOLATILE_FIELD_NAMES: ReadonlySet<string> = new Set([
  "id",
  "request_id",
  "response_id",
  "created",
  "created_at",
  "timestamp",
  "object",
  "system_fingerprint",
]);

/** Return a copy of `value` with volatile fields removed at any depth. */
export function removeVolatileFields(value: JsonValue): JsonValue {
  if (Array.isArray(value)) {
    return value.map((listItem) => removeVolatileFields(listItem));
  }
  if (value !== null && typeof value === "object") {
    const cleanedObject: { [fieldName: string]: JsonValue } = {};
    for (const [fieldName, fieldValue] of Object.entries(value)) {
      if (!VOLATILE_FIELD_NAMES.has(fieldName.toLowerCase())) {
        cleanedObject[fieldName] = removeVolatileFields(fieldValue);
      }
    }
    return cleanedObject;
  }
  return value;
}

/**
 * Serialise a JSON value with object keys sorted at every depth, so two
 * deeply equal values always produce the same string regardless of the
 * key order they were written with.
 */
export function serialiseCanonically(value: JsonValue): string {
  if (Array.isArray(value)) {
    return `[${value.map((listItem) => serialiseCanonically(listItem)).join(",")}]`;
  }
  if (value !== null && typeof value === "object") {
    const sortedFieldNames = Object.keys(value).sort();
    const serialisedFields = sortedFieldNames.map(
      (fieldName) =>
        `${JSON.stringify(fieldName)}:${serialiseCanonically(value[fieldName])}`,
    );
    return `{${serialisedFields.join(",")}}`;
  }
  return JSON.stringify(value);
}

/** True when two requests are equal once volatile fields are removed. */
export function requestsMatch(firstRequest: JsonValue, secondRequest: JsonValue): boolean {
  return (
    serialiseCanonically(removeVolatileFields(firstRequest)) ===
    serialiseCanonically(removeVolatileFields(secondRequest))
  );
}

/**
 * Scrub secrets and personal data out of a value before it is stored.
 *
 * This is the TypeScript counterpart of the Python package's scrubbing
 * module and follows exactly the same rules, so a cassette scrubbed by
 * either implementation is scrubbed the same way: values under sensitive
 * field names are replaced wholesale at any depth (matched
 * case-insensitively), secret-shaped substrings inside strings are
 * replaced in place, and email addresses inside strings are replaced in
 * place. The caller's value is never mutated.
 */

export const REDACTED_PLACEHOLDER = "[REDACTED]";

export const SENSITIVE_FIELD_NAMES: ReadonlySet<string> = new Set([
  "api_key",
  "apikey",
  "api-key",
  "access_token",
  "refresh_token",
  "id_token",
  "authorization",
  "proxy-authorization",
  "x-api-key",
  "password",
  "passwd",
  "secret",
  "client_secret",
  "private_key",
  "session_token",
  "auth_token",
  "bearer_token",
  "cookie",
  "set-cookie",
]);

const SECRET_VALUE_PATTERNS: readonly RegExp[] = [
  // OpenAI / Anthropic style keys: sk-..., sk-ant-..., sk-proj-...
  /sk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}/g,
  // GitHub personal access tokens.
  /gh[pousr]_[A-Za-z0-9]{20,}/g,
  // AWS access key ids.
  /AKIA[0-9A-Z]{16}/g,
  // Bearer tokens in header-style strings.
  /bearer\s+[A-Za-z0-9_\-.=]{16,}/gi,
  // JSON Web Tokens (three base64url segments).
  /eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}/g,
];

const EMAIL_ADDRESS_PATTERN = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g;

/** A JSON-shaped value: the only shape a cassette ever holds. */
export type JsonValue =
  | string
  | number
  | boolean
  | null
  | JsonValue[]
  | { [fieldName: string]: JsonValue };

export type JsonObject = { [fieldName: string]: JsonValue };

/** Return `text` with secret-shaped substrings and emails redacted. */
export function scrubStringValue(text: string): string {
  let scrubbedText = text;
  for (const secretPattern of SECRET_VALUE_PATTERNS) {
    scrubbedText = scrubbedText.replace(secretPattern, REDACTED_PLACEHOLDER);
  }
  return scrubbedText.replace(EMAIL_ADDRESS_PATTERN, REDACTED_PLACEHOLDER);
}

/**
 * Return a scrubbed deep copy of a JSON-shaped `value`.
 *
 * `additionalSensitiveFieldNames` names extra fields whose values must be
 * replaced wholesale (project-specific names the built-in list cannot
 * know about).
 */
export function scrubValue(
  value: JsonValue,
  additionalSensitiveFieldNames: readonly string[] = [],
): JsonValue {
  const sensitiveFieldNames = new Set<string>(SENSITIVE_FIELD_NAMES);
  for (const fieldName of additionalSensitiveFieldNames) {
    sensitiveFieldNames.add(fieldName.toLowerCase());
  }
  return scrubValueRecursively(value, sensitiveFieldNames);
}

function scrubValueRecursively(
  value: JsonValue,
  sensitiveFieldNames: ReadonlySet<string>,
): JsonValue {
  if (Array.isArray(value)) {
    return value.map((listItem) => scrubValueRecursively(listItem, sensitiveFieldNames));
  }
  if (value !== null && typeof value === "object") {
    const scrubbedObject: JsonObject = {};
    for (const [fieldName, fieldValue] of Object.entries(value)) {
      scrubbedObject[fieldName] = sensitiveFieldNames.has(fieldName.toLowerCase())
        ? REDACTED_PLACEHOLDER
        : scrubValueRecursively(fieldValue, sensitiveFieldNames);
    }
    return scrubbedObject;
  }
  if (typeof value === "string") {
    return scrubStringValue(value);
  }
  return value;
}

import type { ApiErrorResponse } from './types';

/**
 * Key mapping from Django/DRF field names to their corresponding
 * form field names used in the UI.
 */
const FIELD_KEY_MAP: Record<string, string> = {
    password_confirm: 'passwordConfirm',
};

/**
 * Normalise a DRF field key to the frontend field name.
 * Falls back to the original key if no mapping exists.
 */
function normaliseFieldKey(key: string): string {
    return FIELD_KEY_MAP[key] ?? key;
}

/**
 * Parse a DRF error response body into a structured errors record.
 *
 * DRF returns non-field errors as the key `"non_field_errors"` or `"detail"`.
 * Field-level errors are returned as `{ fieldName: ["message", ...] }`.
 *
 * @returns A record mapping frontend field names to arrays of error messages,
 *          or `null` if the error body is unparseable.
 */
export function parseApiErrors(
    body: unknown,
): Record<string, string[]> | null {
    if (typeof body !== 'object' || body === null) {
        return null;
    }

    const errors = body as ApiErrorResponse;
    const result: Record<string, string[]> = {};

    // Handle non-field errors (DRF uses "detail" or "non_field_errors")
    const nonFieldErrors = extractStringArray(errors.detail);
    if (nonFieldErrors) {
        result._form = nonFieldErrors;
    }

    const nonFieldKey = errors.non_field_errors;
    if (nonFieldKey !== undefined) {
        const messages = extractStringArray(nonFieldKey);
        if (messages) {
            result._form = [...(result._form ?? []), ...messages];
        }
    }

    // Handle field-level errors
    for (const [key, value] of Object.entries(errors)) {
        // Skip already-handled keys
        if (key === 'detail' || key === 'non_field_errors') {
            continue;
        }
        const messages = extractStringArray(value);
        if (messages && messages.length > 0) {
            const frontendKey = normaliseFieldKey(key);
            result[frontendKey] = messages;
        }
    }

    return Object.keys(result).length > 0 ? result : null;
}

/**
 * Extract an array of error message strings from a DRF error value.
 *
 * DRF field errors can be:
 *   - a string
 *   - an array of strings
 *   - an array of mixed types (nested serializers)
 */
function extractStringArray(value: unknown): string[] | null {
    if (typeof value === 'string') {
        return [value];
    }

    if (Array.isArray(value)) {
        const strings = value.filter(
            (item): item is string => typeof item === 'string',
        );
        return strings.length > 0 ? strings : null;
    }

    return null;
}

import type { z } from 'zod';

// Shared server-action form state helpers (client + server safe).

export type FormStatus = 'idle' | 'success' | 'error';

export type FormState = {
    status: FormStatus;
    message?: string;
    fieldErrors?: Record<string, string[]>;
};

export const initialFormState: FormState = { status: 'idle' };

/** Flattens a ZodError into per-field messages, dropping empty entries. */
export function zodFieldErrors(error: z.ZodError): Record<string, string[]> {
    const flattened = error.flatten().fieldErrors as Record<string, string[] | undefined>;
    const result: Record<string, string[]> = {};
    for (const [field, messages] of Object.entries(flattened)) {
        if (messages && messages.length > 0) {
            result[field] = messages;
        }
    }
    return result;
}

export function formSuccess(message: string): FormState {
    return { status: 'success', message };
}

export function formError(message: string, fieldErrors?: Record<string, string[]>): FormState {
    return fieldErrors ? { status: 'error', message, fieldErrors } : { status: 'error', message };
}

/** Reads each key from FormData; missing or non-string (File) values become ''. Values are not trimmed. */
export function formDataToStrings(formData: FormData, keys: readonly string[]): Record<string, string> {
    const result: Record<string, string> = {};
    for (const key of keys) {
        const value = formData.get(key);
        result[key] = typeof value === 'string' ? value : '';
    }
    return result;
}

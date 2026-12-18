import type { DjangoApiFailure } from '@/lib/auth/django';

import type { DeletionActionState } from './types';

/** Django field names mapped to the form field names used in the UI. */
const FIELD_KEY_MAP: Record<string, string> = {
    confirm_name: 'confirmName',
};

/** Messages for the error codes Django sends without field errors. */
const CODE_MESSAGES: Record<string, string> = {
    deletion_blocked: 'Something still blocks deleting your account. Reload the page to see what it is.',
    deletion_already_pending: 'Your account is already scheduled for deletion.',
    deletion_link_invalid: 'This link is invalid or has expired.',
};

const FALLBACK_MESSAGES = {
    unauthorized: 'Your session has ended. Log in again to continue.',
    unavailable: 'We could not reach AfroUrban right now. Please try again.',
    configuration: 'This site is not configured to manage accounts yet.',
    rate_limited: 'Too many attempts. Wait a moment and try again.',
    forbidden: 'You do not have permission to do this.',
    notFound: 'This item no longer exists. Reload the page.',
    generic: 'Something went wrong. Please try again.',
} as const;

function messages(value: unknown): string[] {
    if (typeof value === 'string') {
        return [value];
    }

    return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : [];
}

/**
 * Turn a failed Django call into form state: DRF field errors go onto their
 * fields, known codes become a form message, and anything else gets a
 * generic message rather than Django's wording.
 */
export function parseDeletionFailure(failure: DjangoApiFailure): Extract<DeletionActionState, { status: 'error' }> {
    if (failure.code !== 'rejected') {
        return { status: 'error', fieldErrors: {}, formError: FALLBACK_MESSAGES[failure.code] };
    }

    const { problem, status } = failure;
    const fieldErrors: Record<string, string[]> = {};
    let formError: string | null = null;

    for (const [key, value] of Object.entries(problem.errors ?? {})) {
        const list = messages(value);

        if (list.length === 0) {
            continue;
        }

        if (key === 'non_field_errors' || key === 'detail') {
            formError = list[0] ?? null;
        } else {
            fieldErrors[FIELD_KEY_MAP[key] ?? key] = list;
        }
    }

    if (problem.code && CODE_MESSAGES[problem.code]) {
        formError = CODE_MESSAGES[problem.code] ?? null;
    } else if (status === 403) {
        formError = problem.detail ?? FALLBACK_MESSAGES.forbidden;
    } else if (status === 404) {
        formError = FALLBACK_MESSAGES.notFound;
    } else if (!formError && Object.keys(fieldErrors).length === 0) {
        formError = FALLBACK_MESSAGES.generic;
    }

    return { status: 'error', fieldErrors, formError };
}

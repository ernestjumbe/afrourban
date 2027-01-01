'use server';

import { after } from 'next/server';

import { countDailyEvent } from '@/app/quizzes/_lib/daily-events';
import { getReservedServerConfig } from '@/lib/env';
import {
    RegistrationInputSchema,
    RegisterSuccessSchema,
    RegisterErrorSchema,
} from './_lib/schemas';
import {
    getProblemCode,
    parseApiErrors,
    TERMS_OUTDATED_MESSAGE,
    TERMS_VERSION_OUTDATED,
} from './_lib/parse-errors';
import type { RegisterResult } from './_lib/types';

/**
 * Register a new user account via the Django REST API.
 *
 * This Server Action runs exclusively on the Next.js server. It accepts
 * validated form input, calls the backend registration endpoint, and
 * returns a structured result that the client can render directly.
 *
 * For passkey mode: a cryptographically random 32-byte password is
 * generated server-side and sent to the backend. The password is never
 * returned to the client. The client is responsible for completing the
 * WebAuthn passkey registration ceremony after this call succeeds.
 *
 * For password mode: the user-provided password is forwarded directly.
 */
export async function registerUser(
    _prevState: unknown,
    formData: FormData,
): Promise<RegisterResult> {
    // ------------------------------------------------------------------
    // 1. Extract and validate input
    // ------------------------------------------------------------------
    const rawInput = {
        username: formData.get('username'),
        email: formData.get('email'),
        dateOfBirth: formData.get('dateOfBirth'),
        password: formData.get('password'),
        passwordConfirm: formData.get('passwordConfirm'),
        authMethod: formData.get('authMethod'),
        acceptedTerms: formData.get('acceptedTerms') === 'true',
    };

    const parsed = RegistrationInputSchema.safeParse(rawInput);

    if (!parsed.success) {
        const fieldErrors: Record<string, string[]> = {};
        for (const issue of parsed.error.issues) {
            const key = issue.path[0] as string;
            if (!fieldErrors[key]) {
                fieldErrors[key] = [];
            }
            fieldErrors[key].push(issue.message);
        }
        return { success: false, errors: fieldErrors };
    }

    const { username, email, dateOfBirth, password, passwordConfirm } = parsed.data;

    // ------------------------------------------------------------------
    // 2. Prepare API payload
    // ------------------------------------------------------------------
    const apiBaseUrl = getReservedServerConfig().apiUrl;
    if (!apiBaseUrl) {
        return {
            success: false,
            error: 'Server configuration error. Please try again later.',
        };
    }

    const termsVersion = formData.get('termsVersion');

    const payload: Record<string, string | boolean> = {
        email,
        username,
        date_of_birth: dateOfBirth,
        password,
        password_confirm: passwordConfirm,
        // Zod above guarantees the checkbox was ticked.
        accept_terms: true,
    };

    if (typeof termsVersion === 'string' && termsVersion.length > 0) {
        payload.terms_version = termsVersion;
    }

    // ------------------------------------------------------------------
    // 3. Call Django registration endpoint
    // ------------------------------------------------------------------
    let response: Response;
    try {
        response = await fetch(`${apiBaseUrl}/auth/register/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
    } catch {
        return {
            success: false,
            error: 'Unable to connect. Please check your connection and try again.',
        };
    }

    // ------------------------------------------------------------------
    // 4. Parse response
    // ------------------------------------------------------------------
    if (response.ok) {
        let body: unknown;
        try {
            body = await response.json();
        } catch {
            return {
                success: false,
                error: 'Received an unexpected response from the server.',
            };
        }

        const successParse = RegisterSuccessSchema.safeParse(body);
        if (!successParse.success) {
            return {
                success: false,
                error: 'Received an unexpected response from the server.',
            };
        }

        const question = formData.get('question');

        if (question) {
            // Adds one to a total. Django is not told which account this is.
            after(() => countDailyEvent(question, 'signed_up'));
        }

        return { success: true, data: successParse.data };
    }

    // Non-OK response — parse DRF error body
    let errorBody: unknown;
    try {
        errorBody = await response.json();
    } catch {
        return {
            success: false,
            error: 'Something went wrong. Please try again.',
        };
    }

    if (response.status === 409 && getProblemCode(errorBody) === TERMS_VERSION_OUTDATED) {
        return { success: false, error: TERMS_OUTDATED_MESSAGE };
    }

    const errors = parseApiErrors(errorBody);
    if (errors) {
        return { success: false, errors };
    }

    // Fallback: if body couldn't be parsed as field errors
    const detail =
        typeof errorBody === 'object' &&
            errorBody !== null &&
            'detail' in errorBody &&
            typeof (errorBody as Record<string, unknown>).detail === 'string'
            ? (errorBody as { detail: string }).detail
            : 'Something went wrong. Please try again.';

    return { success: false, error: detail };
}

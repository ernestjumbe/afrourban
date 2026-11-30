'use server';

import { getReservedServerConfig } from '@/lib/env';
import {
    VerifyEmailInputSchema,
    VerifyEmailSuccessSchema,
    VerifyEmailErrorSchema,
} from '../_lib/schemas';
import type { VerifyEmailResult } from '../_lib/types';

/**
 * Verify a user's email address using the token from the confirmation link.
 *
 * This Server Action runs exclusively on the Next.js server. It extracts
 * the token from the confirmation URL query parameter, sends it to the
 * Django verification endpoint, and returns a structured result.
 */
export async function verifyEmail(token: string): Promise<VerifyEmailResult> {
    // ------------------------------------------------------------------
    // 1. Validate input
    // ------------------------------------------------------------------
    const parsed = VerifyEmailInputSchema.safeParse({ token });
    if (!parsed.success) {
        return {
            success: false,
            error: 'Invalid verification token.',
        };
    }

    // ------------------------------------------------------------------
    // 2. Call Django verification endpoint
    // ------------------------------------------------------------------
    const apiBaseUrl = getReservedServerConfig().apiUrl;
    if (!apiBaseUrl) {
        return {
            success: false,
            error: 'Server configuration error. Please try again later.',
        };
    }

    let response: Response;
    try {
        response = await fetch(
            `${apiBaseUrl}/auth/email-verification/verify/`,
            {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ token: parsed.data.token }),
            },
        );
    } catch {
        return {
            success: false,
            error: 'Unable to connect. Please check your connection and try again.',
        };
    }

    // ------------------------------------------------------------------
    // 3. Parse response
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

        const successParse = VerifyEmailSuccessSchema.safeParse(body);
        if (successParse.success) {
            return { success: true };
        }

        return {
            success: false,
            error: 'Received an unexpected response from the server.',
        };
    }

    // Non-OK — parse DRF error body
    let errorBody: unknown;
    try {
        errorBody = await response.json();
    } catch {
        return {
            success: false,
            error: 'Something went wrong. Please try again.',
        };
    }

    const errorParse = VerifyEmailErrorSchema.safeParse(errorBody);
    if (errorParse.success) {
        return { success: false, error: errorParse.data.detail };
    }

    return {
        success: false,
        error: 'Something went wrong. Please try again.',
    };
}

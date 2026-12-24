'use client';

import { useSearchParams } from 'next/navigation';
import { useEffect, useState } from 'react';

import { verifyEmail } from '../actions';
import type { VerifyEmailResult } from '../../_lib/types';
import { VerificationSuccess } from './VerificationSuccess';
import { VerificationError } from './VerificationError';
import { VerificationInstructions } from './VerificationInstructions';

/**
 * Client-side content for the email verification page.
 *
 * Extracts the `token` query parameter from the URL, sends it to the
 * Django verification endpoint via the `verifyEmail` Server Action, and
 * renders the appropriate result UI (success, error, or instructions).
 *
 * `'use client'` boundary: uses `useSearchParams()` (browser API) and
 * `useState`/`useEffect` for the verification lifecycle.
 */
export function EmailVerificationContent() {
    const searchParams = useSearchParams();
    const token = searchParams.get('token');

    const [result, setResult] = useState<VerifyEmailResult | null>(null);
    const [isLoading, setIsLoading] = useState(!!token);

    useEffect(() => {
        if (!token) {
            return;
        }

        let cancelled = false;

        async function run() {
            const res = await verifyEmail(token!);
            if (!cancelled) {
                setResult(res);
                setIsLoading(false);
            }
        }

        run();

        return () => {
            cancelled = true;
        };
    }, [token]);

    // ------------------------------------------------------------------
    // Loading state
    // ------------------------------------------------------------------
    if (isLoading) {
        return (
            <p className="reading" role="status">
                Verifying your email…
            </p>
        );
    }

    // ------------------------------------------------------------------
    // Missing token → instructional content
    // ------------------------------------------------------------------
    if (!token) {
        return <VerificationInstructions />;
    }

    // ------------------------------------------------------------------
    // Result states
    // ------------------------------------------------------------------
    if (!result) {
        // Shouldn't happen — token exists but no result means still loading
        return null;
    }

    if (result.success) {
        return <VerificationSuccess />;
    }

    return <VerificationError message={result.error} />;
}

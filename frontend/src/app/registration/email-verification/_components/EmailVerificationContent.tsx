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
            <div className="max-w-xl rounded-[24px] border border-white/[0.08] bg-white/[0.03] p-6 md:p-8 text-center">
                <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-[var(--color-gold)]/10">
                    <svg
                        aria-hidden="true"
                        className="h-6 w-6 animate-spin text-[var(--color-gold)]"
                        fill="none"
                        viewBox="0 0 24 24"
                    >
                        <circle
                            className="opacity-25"
                            cx="12"
                            cy="12"
                            r="10"
                            stroke="currentColor"
                            strokeWidth="4"
                        />
                        <path
                            className="opacity-75"
                            fill="currentColor"
                            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
                        />
                    </svg>
                </div>
                <p className="text-[15px] text-white/60">
                    Verifying your email…
                </p>
            </div>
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

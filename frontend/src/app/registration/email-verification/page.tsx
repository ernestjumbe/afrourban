import { Suspense } from 'react';
import type { Metadata } from 'next';
import { EmailVerificationContent } from './_components/EmailVerificationContent';

export const metadata: Metadata = {
    title: 'Verify your email',
    description: 'Confirm your email address to activate your AfroUrban account.',
};

/**
 * Email verification confirmation page — `/registration/email-verification`
 *
 * The page shell comes from the root layout. This page renders a short message that:
 * - Extracts the `token` query parameter
 * - Sends it to the Django verification endpoint via Server Action
 * - Renders success, error, or instructional UI based on the result
 *
 * Token extraction from `useSearchParams()` requires a client component,
 * so the actual logic is delegated to `EmailVerificationContent`.
 */
export default function EmailVerificationPage() {
    return (
        <>
            <Suspense
                fallback={
                    <p className="reading">Loading…</p>
                }
            >
                <EmailVerificationContent />
            </Suspense>
        </>
    );
}

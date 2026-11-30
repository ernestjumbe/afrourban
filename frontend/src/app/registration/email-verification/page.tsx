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
 * The page shell (gold trim, sticky nav, dark canvas) is provided by
 * the root layout. This page renders a centered content panel that:
 * - Extracts the `token` query parameter
 * - Sends it to the Django verification endpoint via Server Action
 * - Renders success, error, or instructional UI based on the result
 *
 * Token extraction from `useSearchParams()` requires a client component,
 * so the actual logic is delegated to `EmailVerificationContent`.
 */
export default function EmailVerificationPage() {
    return (
        <div className="flex justify-center pt-12 lg:pt-20">
            <Suspense
                fallback={
                    <div className="max-w-xl rounded-[24px] border border-white/[0.08] bg-white/[0.03] p-6 md:p-8 text-center">
                        <p className="text-[15px] text-white/60">
                            Loading…
                        </p>
                    </div>
                }
            >
                <EmailVerificationContent />
            </Suspense>
        </div>
    );
}

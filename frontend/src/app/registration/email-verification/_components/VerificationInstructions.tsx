import Link from 'next/link';

/**
 * Instructional state for the email verification confirmation page.
 *
 * Displayed when the page is loaded without a `?token=` query parameter.
 * Explains the verification process and directs the user to check their
 * email or visit the login page.
 *
 * This is a React Server Component.
 */
export function VerificationInstructions() {
    return (
        <div className="max-w-xl space-y-6 rounded-[24px] border border-white/[0.08] bg-white/[0.03] p-6 md:p-8">
            {/* Mail icon */}
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-[var(--color-gold)]/10">
                <svg
                    aria-hidden="true"
                    className="h-7 w-7 text-[var(--color-gold)]"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth={1.5}
                    viewBox="0 0 24 24"
                >
                    <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        d="M21.75 6.75v10.5a2.25 2.25 0 0 1-2.25 2.25h-15a2.25 2.25 0 0 1-2.25-2.25V6.75m19.5 0A2.25 2.25 0 0 0 19.5 4.5h-15a2.25 2.25 0 0 0-2.25 2.25m19.5 0v.243a2.25 2.25 0 0 1-1.07 1.916l-7.5 4.615a2.25 2.25 0 0 1-2.36 0L3.32 8.91a2.25 2.25 0 0 1-1.07-1.916V6.75"
                    />
                </svg>
            </div>

            {/* Heading */}
            <h2 className="text-center font-[var(--font-display)] text-[24px] font-bold leading-[1.1] text-white">
                Verify your email
            </h2>

            {/* Body */}
            <div className="space-y-3 text-center text-[15px] leading-relaxed text-white/60">
                <p>
                    After you create an account, we send a verification link to
                    your email address. Click the link in that email to activate
                    your account.
                </p>
                <p>
                    If you already have an account and need a new verification
                    link, you can request one from the login page.
                </p>
            </div>

            {/* CTA */}
            <Link
                href="/login"
                className="inline-flex h-12 w-full items-center justify-center rounded-full bg-[var(--color-gold)] px-6 text-[12px] font-bold uppercase tracking-[1.5px] text-[#1a1a1a] transition-opacity hover:opacity-90"
            >
                Go to login
            </Link>
        </div>
    );
}

import Link from 'next/link';

/**
 * Success state for the email verification confirmation page.
 *
 * Displayed when the token is valid and the user's email has been
 * successfully verified. Shows a gold-trimmed success card with a
 * link to proceed to login.
 *
 * This is a React Server Component.
 */
export function VerificationSuccess() {
    return (
        <div className="max-w-xl space-y-6 rounded-[24px] border border-white/[0.08] bg-white/[0.03] p-6 md:p-8">
            {/* Success icon */}
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-[var(--color-gold)]/15">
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
                        d="M9 12.75 11.25 15 15 9.75M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z"
                    />
                </svg>
            </div>

            {/* Heading */}
            <h2 className="text-center font-[var(--font-display)] text-[28px] font-bold leading-[1.1] text-white">
                Email verified.
            </h2>

            {/* Body */}
            <p className="text-center text-[15px] leading-relaxed text-white/60">
                Your account is now active. You can log in and start exploring
                AfroUrban.
            </p>

            {/* CTA */}
            <Link
                href="/login"
                className="inline-flex h-12 w-full items-center justify-center rounded-full bg-[var(--color-gold)] px-6 text-[12px] font-bold uppercase tracking-[1.5px] text-[#1a1a1a] transition-opacity hover:opacity-90"
            >
                Log in
            </Link>
        </div>
    );
}

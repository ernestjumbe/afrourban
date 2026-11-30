import Link from 'next/link';

type VerificationErrorProps = {
    /** Human-readable error message from the backend or network layer */
    message: string;
};

/**
 * Error state for the email verification confirmation page.
 *
 * Displayed when the token is invalid, expired, or the verification
 * request failed for another reason. Includes a link to the login
 * page where the user can request a new verification email.
 *
 * This is a React Server Component.
 */
export function VerificationError({ message }: VerificationErrorProps) {
    return (
        <div className="max-w-xl space-y-6 rounded-[24px] border border-red-500/15 bg-red-500/[0.03] p-6 md:p-8">
            {/* Error icon */}
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-red-500/10">
                <svg
                    aria-hidden="true"
                    className="h-7 w-7 text-red-400"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth={1.5}
                    viewBox="0 0 24 24"
                >
                    <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        d="M12 9v3.75m9-.75a9 9 0 1 1-18 0 9 9 0 0 1 18 0Zm-9 3.75h.008v.008H12v-.008Z"
                    />
                </svg>
            </div>

            {/* Heading */}
            <h2 className="text-center font-[var(--font-display)] text-[24px] font-bold leading-[1.1] text-white">
                Verification failed
            </h2>

            {/* Error message */}
            <p className="text-center text-[15px] leading-relaxed text-white/60">
                {message}
            </p>

            {/* Actions */}
            <div className="space-y-3">
                <Link
                    href="/login"
                    className="inline-flex h-12 w-full items-center justify-center rounded-full bg-[var(--color-gold)] px-6 text-[12px] font-bold uppercase tracking-[1.5px] text-[#1a1a1a] transition-opacity hover:opacity-90"
                >
                    Go to login
                </Link>
                <p className="text-center text-[13px] text-white/35">
                    From the login page you can request a new verification
                    email.
                </p>
            </div>
        </div>
    );
}

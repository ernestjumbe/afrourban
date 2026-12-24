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
        <div className="status-page">
            <h1 className="title">
                Verification failed
            </h1>

            <p className="reading">
                {message}
            </p>

            <div className="grid justify-items-start gap-4">
                <Link
                    href="/login"
                    className="btn"
                >
                    Go to login
                </Link>
                <p className="reading">
                    From the login page you can request a new verification
                    email.
                </p>
            </div>
        </div>
    );
}

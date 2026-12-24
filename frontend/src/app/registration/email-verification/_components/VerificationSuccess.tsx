import Link from 'next/link';

/**
 * Success state for the email verification confirmation page.
 *
 * Displayed when the token is valid and the user's email has been
 * successfully verified. Shows a message with a
 * link to proceed to login.
 *
 * This is a React Server Component.
 */
export function VerificationSuccess() {
    return (
        <div className="status-page">
            <h1 className="title">
                Email verified.
            </h1>

            <p className="reading">
                Your account is now active. You can log in and start exploring
                AfroUrban.
            </p>

            <Link
                href="/login"
                className="btn"
            >
                Log in
            </Link>
        </div>
    );
}

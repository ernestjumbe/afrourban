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
        <div className="status-page">
            <h1 className="title">
                Verify your email
            </h1>

            <div className="grid gap-4">
                <p className="reading">
                    After you create an account, we send a verification link to
                    your email address. Click the link in that email to activate
                    your account.
                </p>
                <p className="reading">
                    If you already have an account and need a new verification
                    link, you can request one from the login page.
                </p>
            </div>

            <Link
                href="/login"
                className="btn"
            >
                Go to login
            </Link>
        </div>
    );
}

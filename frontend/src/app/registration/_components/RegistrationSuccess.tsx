import Link from 'next/link';

type RegistrationSuccessProps = {
    /** The email address the verification was sent to */
    email: string;
};

/**
 * Post-submission success state for the registration form.
 *
 * Displays a message instructing the user to
 * check their email for the verification link. Includes a link to
 * the login page for users who already verified (edge case).
 *
 * This is a React Server Component.
 */
export function RegistrationSuccess({ email }: RegistrationSuccessProps) {
    return (
        <div className="status-page">
            <h1 className="title">
                Check your email
            </h1>

            <div className="grid gap-4">
                <p className="reading">
                    We sent a verification link to{' '}
                    <strong className="text-ink">{email}</strong>.
                </p>
                <p className="reading">
                    Click the link in the email to activate your account. The
                    link expires in 7 days.
                </p>
                <p className="reading">
                    Don&rsquo;t see the email? Check your spam folder or try
                    again from the login page.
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

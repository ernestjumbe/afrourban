import type { Metadata } from 'next';

import { RequestResetForm } from './_components/RequestResetForm';

export const metadata: Metadata = {
    title: 'Reset your password',
    description: 'Get a link to set a new AfroUrban password.',
};

/** Ask for a password reset link — `/password-reset` */
export default function PasswordResetPage() {
    return (
        <div className="registration-page">
            <section className="registration-intro">
                <h1 className="registration-intro__title">Forgot your password?</h1>
                <p className="registration-intro__body">
                    It happens. Tell us the email address you signed up with, and we will send you a link to set a new one.
                </p>
            </section>

            <section className="registration-form" aria-labelledby="request-reset-title">
                <h2 id="request-reset-title" className="registration-form__title">
                    Get a reset link.
                </h2>

                <RequestResetForm />
            </section>
        </div>
    );
}

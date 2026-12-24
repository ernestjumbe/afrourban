import type { Metadata } from 'next';

import { ConfirmResetForm, InvalidResetLink } from './_components/ConfirmResetForm';
import { ResetTokenSchema } from './_lib/schemas';

export const metadata: Metadata = {
    title: 'Set a new password',
    description: 'Set a new password for your AfroUrban account.',
    robots: { index: false },
    // The address holds the one-time token: never pass it on to another page.
    referrer: 'no-referrer',
};

type ConfirmPageProps = {
    searchParams: Promise<{ token?: string | string[] }>;
};

/**
 * Set a new password — `/password-reset/confirm?token=…`
 *
 * Opening the page does nothing, so a link preview or mail scanner cannot use
 * up the link. The token goes to Django only when the form is submitted.
 */
export default async function ConfirmPasswordResetPage({ searchParams }: ConfirmPageProps) {
    const token = ResetTokenSchema.safeParse((await searchParams).token);

    return (
        <div className="registration-page registration-page--panel-first">
            <section className="registration-intro">
                <h1 className="registration-intro__title">Set a new password.</h1>
                <p className="registration-intro__body">
                    Pick one you do not use anywhere else. Your other devices will be signed out, so you will need to log in again there.
                </p>
            </section>

            <section className="registration-form" aria-labelledby="confirm-reset-title">
                <h2 id="confirm-reset-title" className="registration-form__title">
                    Your new password.
                </h2>

                {token.success ? <ConfirmResetForm token={token.data} /> : <InvalidResetLink />}
            </section>
        </div>
    );
}

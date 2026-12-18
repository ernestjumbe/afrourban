import type { Metadata } from 'next';
import { CancelDeletionForm, InvalidLink } from './_components/cancel-deletion-form';
import { INVALID_LINK_MESSAGE } from './_lib/messages';

export const metadata: Metadata = {
    title: 'Keep your account',
    description: 'Cancel a scheduled AfroUrban account deletion.',
    robots: { index: false },
};

type CancelPageProps = {
    searchParams: Promise<{ token?: string | string[] }>;
};

/**
 * Cancel a scheduled deletion — `/account-deletion/cancel?token=…`
 *
 * Public on purpose: the account is switched off while deletion is pending,
 * so its owner cannot log in. Nothing happens until the button is pressed,
 * so a link preview or mail scanner cannot cancel by opening the URL.
 */
export default async function CancelAccountDeletionPage({ searchParams }: CancelPageProps) {
    const { token } = await searchParams;
    const value = typeof token === 'string' ? token.trim() : '';

    return (
        <div className="registration-page registration-page--panel-first">
            <section className="registration-intro">
                <p className="registration-eyebrow">Account</p>
                <h1 className="registration-intro__title registration-intro__title--wide">Changed your mind?</h1>
                <p className="registration-intro__body">
                    A deleted account waits until its deletion date before anything is removed. Keep it before then, and everything comes
                    back as it was: your profile, your events, and your sign-in.
                </p>
            </section>

            <section className="registration-form" aria-labelledby="cancel-deletion-title">
                <p className="registration-eyebrow">Account</p>
                <h2 id="cancel-deletion-title" className="registration-form__title">
                    Stay with us.
                </h2>

                {value ? <CancelDeletionForm token={value} /> : <InvalidLink message={INVALID_LINK_MESSAGE} />}
            </section>
        </div>
    );
}

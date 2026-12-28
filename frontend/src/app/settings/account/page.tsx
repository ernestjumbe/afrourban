import { redirect } from 'next/navigation';

import { auth, isAuthConfigured } from '@/auth';
import { fetchAccountDeletionStatus } from '@/lib/auth/django';
import { getDjangoAccessToken } from '@/lib/auth/session-token';
import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';
import { pageMetadata } from '@/lib/share/metadata';

import { DeleteAccountForm } from './_components/delete-account-form';
import { DeletionBlockers } from './_components/deletion-blockers';

export const metadata = pageMetadata('account-settings');

/** The image is built without `AUTH_SECRET`; prerendering would store the redirect to /login for everyone. */
export const dynamic = 'force-dynamic';

const LOGIN_REDIRECT = '/login?callbackUrl=%2Fsettings%2Faccount';

/**
 * Account settings — `/settings/account`
 *
 * Same layout as sign-up and login (`guide/RECIPES.md`): intro on the left, one
 * panel on the right. The panel lists what blocks deletion, or offers the
 * delete form. All Django calls run here on the server; the browser only
 * talks to the Server Actions.
 */
export default async function AccountSettingsPage() {
    if (!isAuthConfigured() || !(await auth())?.user) {
        redirect(LOGIN_REDIRECT);
    }

    const accessToken = await getDjangoAccessToken();

    if (!accessToken) {
        redirect(LOGIN_REDIRECT);
    }

    const result = await fetchAccountDeletionStatus(accessToken);

    if (!result.ok && result.code === 'unauthorized') {
        redirect(LOGIN_REDIRECT);
    }

    const graceDays = result.ok ? result.data.grace_days : 30;

    return (
        <div className="registration-page registration-page--panel-first">
            <section className="registration-intro">
                <h1 className="registration-intro__title">Leaving AfroUrban.</h1>
                <p className="registration-intro__body">
                    Deleting your account removes your profile, {EVENTS_AND_BRAND_SPACES_ENABLED ? 'your personal events, ' : ''}your quiz history, and your passkeys. Stories and
                    quizzes you wrote for the editors stay published, without your name.
                </p>

                <ul className="registration-intro__list">
                    <IntroItem title={`${graceDays} days to change your mind`}>
                        Your account is removed for good {graceDays} days after you ask. Until then it is only switched off.
                    </IntroItem>
                    <IntroItem title="Signed out straight away">
                        You are signed out on every device as soon as you confirm, and you cannot log in while deletion is pending.
                    </IntroItem>
                    <IntroItem title="One link to undo it">
                        We email you a link that cancels the deletion. Use it any time before the {graceDays} days are up.
                    </IntroItem>
                </ul>
            </section>

            <section className="registration-form" aria-labelledby="account-deletion-title">
                <h2 id="account-deletion-title" className="registration-form__title">
                    {result.ok && result.data.can_delete ? 'Are you sure?' : 'Not just yet.'}
                </h2>

                {!result.ok ? (
                    <div className="registration-error-box account-panel__spaced" role="alert">
                        <p>We could not load your account details right now. Please reload the page in a moment.</p>
                    </div>
                ) : result.data.can_delete ? (
                    <DeleteAccountForm graceDays={graceDays} />
                ) : (
                    <DeletionBlockers blockers={result.data.blockers} />
                )}
            </section>
        </div>
    );
}

function IntroItem({ title, children }: { title: string; children: React.ReactNode }) {
    return (
        <li className="registration-intro__item">
            <svg aria-hidden="true" fill="none" stroke="currentColor" strokeWidth={1.5} viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 3l9 9-9 9-9-9 9-9Z" />
            </svg>
            <div>
                <p className="registration-intro__item-title">{title}</p>
                <p className="registration-intro__item-body">{children}</p>
            </div>
        </li>
    );
}

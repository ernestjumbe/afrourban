import Link from 'next/link';

import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';

/**
 * Intro beside the form for the registration page.
 *
 * What an account gives you, and a link to the login page.
 * React Server Component: no client interactivity.
 */
export function RegistrationIntro() {
    return (
        <section className="registration-intro">
            <h1 className="registration-intro__title">
                Create your account.
            </h1>

            <p className="registration-intro__body">
                {EVENTS_AND_BRAND_SPACES_ENABLED
                    ? 'One account to play quizzes, find events, and add your own Brand Space.'
                    : 'One account to play quizzes, on your own or live with others.'}{' '}
                Free, takes a minute, no algorithm.
            </p>

            <ul className="registration-intro__list" role="list">
                <li className="registration-intro__item">
                    <svg
                        aria-hidden="true"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth={1.5}
                        viewBox="0 0 24 24"
                    >
                        <path
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            d="M9 12.75 11.25 15 15 9.75m-3-7.036A11.959 11.959 0 0 1 3.598 6 11.99 11.99 0 0 0 3 9.749c0 5.592 3.824 10.29 9 11.623 5.176-1.332 9-6.03 9-11.622 0-1.31-.21-2.571-.598-3.751h-.152c-3.196 0-6.1-1.248-8.25-3.285Z"
                        />
                    </svg>
                    <div>
                        <p className="registration-intro__item-title">
                            Passkey by default
                        </p>
                        <p className="registration-intro__item-body">
                            Sign in with your face or fingerprint — no password
                            to forget or leak.
                        </p>
                    </div>
                </li>

                <li className="registration-intro__item">
                    <svg
                        aria-hidden="true"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth={1.5}
                        viewBox="0 0 24 24"
                    >
                        <path
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0 3.181 3.183a8.25 8.25 0 0 0 13.803-3.7M4.031 9.865a8.25 8.25 0 0 1 13.803-3.7l3.181 3.182"
                        />
                    </svg>
                    <div>
                        <p className="registration-intro__item-title">
                            Prefer a password?
                        </p>
                        <p className="registration-intro__item-body">
                            Toggle to password mode on the form. Either way,
                            your secret never leaves your device unencrypted.
                        </p>
                    </div>
                </li>

                <li className="registration-intro__item">
                    <svg
                        aria-hidden="true"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth={1.5}
                        viewBox="0 0 24 24"
                    >
                        <path
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            d="M21.75 6.75v10.5a2.25 2.25 0 0 1-2.25 2.25h-15a2.25 2.25 0 0 1-2.25-2.25V6.75m19.5 0A2.25 2.25 0 0 0 19.5 4.5h-15a2.25 2.25 0 0 0-2.25 2.25m19.5 0v.243a2.25 2.25 0 0 1-1.07 1.916l-7.5 4.615a2.25 2.25 0 0 1-2.36 0L3.32 8.91a2.25 2.25 0 0 1-1.07-1.916V6.75"
                        />
                    </svg>
                    <div>
                        <p className="registration-intro__item-title">
                            No spam, ever
                        </p>
                        <p className="registration-intro__item-body">
                            We email you only when you ask us to. One Friday
                            dispatch — that&rsquo;s the deal.
                        </p>
                    </div>
                </li>
            </ul>

            <p className="registration-intro__login-prompt">
                Already have an account?
            </p>
            <Link
                href="/login"
                className="btn btn-line"
            >
                Log in
            </Link>
        </section>
    );
}

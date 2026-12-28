import Link from 'next/link';

import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';

/**
 * Intro beside the login form.
 * React Server Component: no client interactivity.
 */
export function LoginIntro() {
    return (
        <section className="registration-intro">
            <h1 className="registration-intro__title">Log in.</h1>

            <p className="registration-intro__body">
                {EVENTS_AND_BRAND_SPACES_ENABLED
                    ? 'Play quizzes, see what is coming up, and look after your Brand Space.'
                    : 'Play quizzes, on your own or live with others.'}
            </p>

            <p className="registration-intro__login-prompt">New to AfroUrban?</p>
            <Link href="/registration" className="btn btn-line">
                Create an account
            </Link>
        </section>
    );
}

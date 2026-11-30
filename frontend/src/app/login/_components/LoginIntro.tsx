import Link from 'next/link';

/**
 * Left-panel editorial intro for the login page (Auth Page recipe).
 * React Server Component: no client interactivity.
 */
export function LoginIntro() {
    return (
        <section className="registration-intro">
            <p className="registration-eyebrow">Welcome back</p>

            <h1 className="registration-intro__title">Log in.</h1>

            <p className="registration-intro__body">
                Pick up where you left off: the stories you follow, the events you saved, and the work you have pitched to the editors.
            </p>

            <p className="registration-intro__login-prompt">New to AfroUrban?</p>
            <Link href="/registration" className="registration-intro__login">
                Create an account
            </Link>
        </section>
    );
}

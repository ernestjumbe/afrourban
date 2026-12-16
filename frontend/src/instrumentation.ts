import type { Instrumentation } from 'next';

/*
 * Optional Sentry for the Next.js server. Nothing loads unless SENTRY_FRONTEND_DSN
 * is set. Server-side only: there is deliberately no NEXT_PUBLIC_* DSN, so the
 * browser bundle never contains Sentry or the DSN.
 */

function sentryDsn(): string | undefined {
    if (process.env.NEXT_RUNTIME !== 'nodejs') {
        return undefined;
    }

    return process.env.SENTRY_FRONTEND_DSN || undefined;
}

export async function register(): Promise<void> {
    const dsn = sentryDsn();

    if (!dsn) {
        return;
    }

    const Sentry = await import('@sentry/nextjs');

    Sentry.init({
        dsn,
        environment: process.env.SENTRY_ENVIRONMENT || 'production',
        release: process.env.RELEASE_ID || undefined,
        tracesSampleRate: 0,
        // No user identity, no cookies (the Auth.js session cookie holds the
        // encrypted tokens) and no request bodies (they carry passwords).
        dataCollection: { userInfo: false, cookies: false, httpBodies: [] },
    });
}

export const onRequestError: Instrumentation.onRequestError = async (...args) => {
    if (!sentryDsn()) {
        return;
    }

    const Sentry = await import('@sentry/nextjs');

    Sentry.captureRequestError(...args);
};

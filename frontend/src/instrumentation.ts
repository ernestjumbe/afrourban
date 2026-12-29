import type { Instrumentation } from 'next';

/*
 * Optional Sentry for the Next.js server. Nothing loads unless SENTRY_FRONTEND_DSN
 * is set. Server-side only: there is deliberately no NEXT_PUBLIC_* DSN, so the
 * browser bundle never contains Sentry or the DSN. Browser errors go to another project,
 * through Google Tag Manager (docs/features/google-tag-manager/sentry.md).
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
        // encrypted tokens), no request bodies (they carry passwords), no query strings
        // (searches and one-time tokens) and no headers that repeat them, such as Referer.
        dataCollection: {
            userInfo: false,
            cookies: false,
            httpBodies: [],
            urlQueryParams: false,
            httpHeaders: { allow: ['user-agent'] },
        },
    });
}

/**
 * Remove what can hold an emailed one-time token: the query string of the page
 * (`?token=…`) and the address of the page before it.
 */
function withoutTokens(request: Parameters<Instrumentation.onRequestError>[1]): typeof request {
    return {
        ...request,
        path: request.path.split('?')[0] ?? '',
        headers: Object.fromEntries(Object.entries(request.headers).filter(([name]) => name.toLowerCase() !== 'referer')),
    };
}

export const onRequestError: Instrumentation.onRequestError = async (error, request, context) => {
    if (!sentryDsn()) {
        return;
    }

    const Sentry = await import('@sentry/nextjs');

    Sentry.captureRequestError(error, withoutTokens(request), context);
};

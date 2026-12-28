import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';

import { auth, isAuthConfigured } from '@/auth';
import { SESSION_COOKIE_PATTERN, withoutUnchangedSessionCookie } from '@/lib/auth/session-writes';
import { buildTermsAcceptUrl, isTermsGateExemptPath } from '@/lib/auth/terms-gate';
import { isClosedPath } from '@/lib/features';
import { siteExtensionPoints } from '@/lib/site-config';

export function isReservedProtectedPath(pathname: string) {
    return siteExtensionPoints.authRoutePrefixes.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`));
}

function continueRequest(request: NextRequest) {
    const requestHeaders = new Headers(request.headers);

    requestHeaders.set('x-afrourban-pathname', request.nextUrl.pathname);
    requestHeaders.set('x-afrourban-search', request.nextUrl.search);

    if (isReservedProtectedPath(request.nextUrl.pathname)) {
        requestHeaders.set('x-afrourban-auth-mode', 'reserved');
    }

    return NextResponse.next({
        request: {
            headers: requestHeaders,
        },
    });
}

function isExpiredCookie(attributes: string[]): boolean {
    return attributes.some((attribute) => {
        const [key, value = ''] = attribute.split('=').map((part) => part.trim());

        if (key.toLowerCase() === 'max-age') {
            return Number(value) <= 0;
        }

        return key.toLowerCase() === 'expires' && Date.parse(value) <= Date.now();
    });
}

/**
 * When Auth.js refreshes the Django tokens it writes the new session cookie to
 * the response only. Copy it into the forwarded request too, so server
 * components and server actions in this same request read the fresh access
 * token instead of the expired one.
 */
export function forwardRefreshedSessionCookie(request: NextRequest, response: Response): void {
    const overriddenHeaders = response.headers.get('x-middleware-override-headers');

    // Only pass-through responses forward request headers; redirects do not.
    if (!overriddenHeaders) {
        return;
    }

    const updates = new Map<string, string | null>();

    for (const setCookie of response.headers.getSetCookie()) {
        const [pair = '', ...attributes] = setCookie.split(';');
        const separator = pair.indexOf('=');
        const name = pair.slice(0, separator).trim();

        if (separator > 0 && SESSION_COOKIE_PATTERN.test(name)) {
            const value = pair.slice(separator + 1).trim();

            updates.set(name, value === '' || isExpiredCookie(attributes) ? null : value);
        }
    }

    if (updates.size === 0) {
        return;
    }

    const cookies = new Map(request.cookies.getAll().map((cookie) => [cookie.name, cookie.value]));

    for (const [name, value] of updates) {
        if (value === null) {
            cookies.delete(name);
        } else {
            cookies.set(name, value);
        }
    }

    const keys = overriddenHeaders.split(',');

    response.headers.set(
        'x-middleware-request-cookie',
        [...cookies].map(([name, value]) => `${name}=${value}`).join('; '),
    );

    if (!keys.includes('cookie')) {
        response.headers.set('x-middleware-override-headers', [...keys, 'cookie'].join(','));
    }
}

/*
 * Running Auth.js here is what persists a rotated Django refresh token: the
 * proxy can write the updated session cookie, server components cannot.
 */
const authenticatedProxy = auth((request) => {
    if (!request.auth && isReservedProtectedPath(request.nextUrl.pathname)) {
        const loginUrl = new URL('/login', request.nextUrl.origin);

        loginUrl.searchParams.set('callbackUrl', `${request.nextUrl.pathname}${request.nextUrl.search}`);

        return NextResponse.redirect(loginUrl);
    }

    // Signed-in users must accept a new Terms of Service version before continuing.
    if (request.auth?.termsNeedsAcceptance && !isTermsGateExemptPath(request.nextUrl.pathname)) {
        return NextResponse.redirect(
            buildTermsAcceptUrl(request.nextUrl.origin, request.nextUrl.pathname, request.nextUrl.search),
        );
    }

    return continueRequest(request);
});

export async function proxy(request: NextRequest) {
    /*
     * No page has the address `/not-open`, so the visitor gets "Page not found" with a 404. Before
     * Auth.js, for two reasons: nobody should log in to be told that a page does not exist, and
     * Auth.js puts the public address into the request. Behind the gateway Next.js would take a
     * rewrite to that for another website.
     */
    if (isClosedPath(request.nextUrl.pathname)) {
        return NextResponse.rewrite(new URL('/not-open', request.nextUrl));
    }

    // Without AUTH_SECRET the site still serves public pages; login reports a configuration error.
    if (!isAuthConfigured()) {
        return continueRequest(request);
    }

    const response = await withoutUnchangedSessionCookie(async () =>
        authenticatedProxy(request, { params: Promise.resolve({}) }),
    );

    if (response) {
        forwardRefreshedSessionCookie(request, response);
    }

    return response;
}

// The bell's count (/api/notifications/count) skips the proxy, because the proxy refreshes the
// login and a background request must not. Health probes (/api/live, /api/health) skip the proxy: they must not depend on
// Auth.js or touch session cookies. The logo files and share images skip it too, or
// the terms gate would redirect them. Local image uploads (/api/uploads/) skip it because Next.js
// keeps at most 10 MB of a body for a request that passes the proxy: a 10 MB image and its form
// fields would arrive cut off, without an error. That route checks the session itself.
export const config = {
    matcher: ['/((?!api/auth|api/live|api/health|api/notifications/count|api/uploads/|_next/static|_next/image|favicon.ico|icon.svg|brand/|og/).*)'],
};

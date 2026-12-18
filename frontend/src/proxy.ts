import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';

import { auth, isAuthConfigured } from '@/auth';
import { buildTermsAcceptUrl, isTermsGateExemptPath } from '@/lib/auth/terms-gate';
import { siteExtensionPoints } from '@/lib/site-config';

export function isReservedProtectedPath(pathname: string) {
    return siteExtensionPoints.authRoutePrefixes.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`));
}

function continueRequest(request: NextRequest) {
    const requestHeaders = new Headers(request.headers);

    requestHeaders.set('x-afrourban-pathname', request.nextUrl.pathname);

    if (isReservedProtectedPath(request.nextUrl.pathname)) {
        requestHeaders.set('x-afrourban-auth-mode', 'reserved');
    }

    return NextResponse.next({
        request: {
            headers: requestHeaders,
        },
    });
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

export function proxy(request: NextRequest) {
    // Without AUTH_SECRET the site still serves public pages; login reports a configuration error.
    if (!isAuthConfigured()) {
        return continueRequest(request);
    }

    return authenticatedProxy(request, { params: Promise.resolve({}) });
}

export const config = {
    matcher: ['/((?!api/auth|_next/static|_next/image|favicon.ico).*)'],
};

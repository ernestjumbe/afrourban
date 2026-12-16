import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';

import { auth, isAuthConfigured } from '@/auth';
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

    return continueRequest(request);
});

export function proxy(request: NextRequest) {
    // Without AUTH_SECRET the site still serves public pages; login reports a configuration error.
    if (!isAuthConfigured()) {
        return continueRequest(request);
    }

    return authenticatedProxy(request, { params: Promise.resolve({}) });
}

// Health probes (/api/live, /api/health) skip the proxy: they must not depend on
// Auth.js or touch session cookies.
export const config = {
    matcher: ['/((?!api/auth|api/live|api/health|_next/static|_next/image|favicon.ico).*)'],
};

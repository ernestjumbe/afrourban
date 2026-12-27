import { cookies } from 'next/headers';
import { getToken } from 'next-auth/jwt';

import { getReservedServerConfig } from '@/lib/env';

import { refreshTokens } from './django';

/** Matches the leeway in `auth.ts`: treat a token this close to expiry as expired. */
const REFRESH_LEEWAY_MS = 30_000;

const SECURE_COOKIE_PREFIX = '__Secure-authjs.session-token';

/** The decrypted session, or null without a usable one. */
async function readSession() {
    // Read the cookies first, even without a secret. The production image is built without one, and
    // a page that never reads the cookies is prerendered: everyone would get its signed-out version.
    const cookieStore = await cookies();
    const secret = getReservedServerConfig().authSecret;

    if (!secret) {
        return null;
    }

    const secureCookie = cookieStore.getAll().some((cookie) => cookie.name.startsWith(SECURE_COOKIE_PREFIX));
    const token = await getToken({
        req: { headers: { cookie: cookieStore.toString() } },
        secret,
        secureCookie,
    });

    if (!token?.accessToken || !token.refreshToken) {
        return null;
    }

    const isFresh = !token.accessTokenExpires || Date.now() < token.accessTokenExpires - REFRESH_LEEWAY_MS;

    return { accessToken: token.accessToken, refreshToken: token.refreshToken, isFresh };
}

/**
 * Read the Django access token from the encrypted Auth.js session cookie.
 * Server-only: the token never reaches the browser.
 *
 * The proxy refreshes an expiring session before the request reaches a page
 * or Server Action, but the request may still carry the old cookie. In that
 * case `refreshTokens` returns the proxy's result from its shared cache, so
 * the single-use refresh token is not spent twice.
 */
export async function getDjangoAccessToken(): Promise<string | null> {
    const session = await readSession();

    if (!session || session.isFresh) {
        return session?.accessToken ?? null;
    }

    const refreshed = await refreshTokens(session.refreshToken);

    return refreshed.status === 'refreshed' ? refreshed.tokens.accessToken : null;
}

/**
 * The access token only while it is valid. For requests in the background: it
 * never refreshes, because a refresh at the same time as a page load, in the
 * other frontend copy, could sign the user out.
 */
export async function peekDjangoAccessToken(): Promise<string | null> {
    const session = await readSession();

    return session?.isFresh ? session.accessToken : null;
}

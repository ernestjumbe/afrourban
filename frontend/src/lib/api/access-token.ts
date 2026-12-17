import { getToken } from 'next-auth/jwt';
import { headers } from 'next/headers';
import { redirect } from 'next/navigation';

/**
 * Server-only access to the Django access token kept in the encrypted Auth.js
 * session cookie. The token never reaches the browser: the session callback in
 * `src/auth.ts` exposes identity only. Never import this from a client component.
 */

/** A token this close to expiry is treated as expired; the proxy refreshes it on the next request. */
const EXPIRY_LEEWAY_MS = 5_000;

/** Return the current Django access token, or null when there is no usable session. */
export async function readAccessToken(): Promise<string | null> {
    const secret = process.env.AUTH_SECRET;

    if (!secret) {
        return null;
    }

    const requestHeaders = await headers();

    // Auth.js prefixes the cookie with __Secure- on HTTPS; try both names.
    for (const secureCookie of [true, false]) {
        const token = await getToken({ req: { headers: requestHeaders }, secret, secureCookie });

        if (token?.accessToken && token.accessTokenExpires && Date.now() < token.accessTokenExpires - EXPIRY_LEEWAY_MS) {
            return token.accessToken;
        }
    }

    return null;
}

/** Path to send the user back to after signing in again. Set by `src/proxy.ts`. */
export async function currentPathname(): Promise<string> {
    return (await headers()).get('x-afrourban-pathname') ?? '/account';
}

/** Return the current Django access token, or redirect to /login when the session is missing or expired. */
export async function getAccessToken(): Promise<string> {
    const token = await readAccessToken();

    if (token) {
        return token;
    }

    redirect(`/login?callbackUrl=${encodeURIComponent(await currentPathname())}`);
}

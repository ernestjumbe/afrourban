import { getToken, type JWT } from 'next-auth/jwt';
import { headers } from 'next/headers';

/**
 * Read the encrypted Auth.js session token on the server (server actions and
 * route handlers only). It holds the Django access and refresh tokens, which
 * never reach the browser.
 */
export async function getServerSessionToken(): Promise<JWT | null> {
    const secret = process.env.AUTH_SECRET;

    if (!secret) {
        return null;
    }

    const requestHeaders = await headers();

    // The cookie is `__Secure-`-prefixed on HTTPS deployments and plain on local HTTP.
    for (const secureCookie of [true, false]) {
        const token = await getToken({ req: { headers: requestHeaders }, secret, secureCookie });

        if (token) {
            return token;
        }
    }

    return null;
}

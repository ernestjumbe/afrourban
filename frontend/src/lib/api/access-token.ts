import { headers } from 'next/headers';
import { redirect } from 'next/navigation';

import { getDjangoAccessToken } from '@/lib/auth/session-token';

/**
 * Server-only access to the Django access token for the account pages. Reading
 * and refreshing the token is `getDjangoAccessToken` in `@/lib/auth/session-token`;
 * this module adds the redirect-to-login behaviour that `django-client.ts` needs.
 * Never import this from a client component.
 */

/** Return the current Django access token, or null when there is no usable session. */
export async function readAccessToken(): Promise<string | null> {
    return getDjangoAccessToken();
}

/** Path and query to send the user back to after signing in again. Set by `src/proxy.ts`. */
export async function currentPathname(): Promise<string> {
    const requestHeaders = await headers();
    const pathname = requestHeaders.get('x-afrourban-pathname');

    return pathname ? `${pathname}${requestHeaders.get('x-afrourban-search') ?? ''}` : '/account';
}

/** Return the current Django access token, or redirect to /login when the session is missing or expired. */
export async function getAccessToken(): Promise<string> {
    const token = await readAccessToken();

    if (token) {
        return token;
    }

    redirect(`/login?callbackUrl=${encodeURIComponent(await currentPathname())}`);
}

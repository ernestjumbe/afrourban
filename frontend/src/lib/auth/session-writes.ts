import { AsyncLocalStorage } from 'node:async_hooks';

/** The Auth.js session cookie, whole or split into numbered chunks. */
export const SESSION_COOKIE_PATTERN = /^(__Secure-)?authjs\.session-token(\.\d+)?$/;

const sessionRead = new AsyncLocalStorage<{ changed: boolean }>();

/** Called by the `jwt` callback when the session differs from the one the request carried. */
export function markSessionChanged(): void {
    const read = sessionRead.getStore();

    if (read) {
        read.changed = true;
    }
}

function setsSessionCookie(setCookie: string): boolean {
    const [pair = ''] = setCookie.split(';');
    const separator = pair.indexOf('=');

    return SESSION_COOKIE_PATTERN.test(pair.slice(0, separator).trim()) && pair.slice(separator + 1).trim() !== '';
}

/**
 * Run an Auth.js handler that reads the session, and keep its session cookie
 * only if the session changed (a token refresh) or ended.
 *
 * Auth.js answers every read with a Set-Cookie holding the session the request
 * carried. When a server action updates the session meanwhile, a slower read
 * would put the old session back: a user who had just accepted the Terms was
 * asked again, and a new username or a sign-out could be undone.
 *
 * Nothing is lost by not extending the cookie on each read. It lasts as long as
 * the Django refresh token inside it, and both are renewed by a refresh.
 */
export async function withoutUnchangedSessionCookie<T extends Response | undefined | void>(
    handler: () => Promise<T>,
): Promise<T> {
    const read = { changed: false };
    const response = await sessionRead.run(read, handler);

    if (!response || read.changed) {
        return response;
    }

    const setCookies = response.headers.getSetCookie();

    // Without a new value these are deletions of a session that ended or cannot be read.
    if (!setCookies.some(setsSessionCookie)) {
        return response;
    }

    response.headers.delete('set-cookie');

    for (const setCookie of setCookies) {
        if (!SESSION_COOKIE_PATTERN.test(setCookie.slice(0, setCookie.indexOf('=')).trim())) {
            response.headers.append('set-cookie', setCookie);
        }
    }

    return response;
}

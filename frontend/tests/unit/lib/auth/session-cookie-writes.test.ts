// @vitest-environment node
import { NextRequest } from 'next/server';
import { decode, encode } from 'next-auth/jwt';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { GET, POST } from '@/app/api/auth/[...nextauth]/route';
import { type SessionUpdate, updateSession } from '@/auth';
import { resetRefreshCacheForTests } from '@/lib/auth/django';
import { resetRuntimeConfigForTests } from '@/lib/env';
import { proxy } from '@/proxy';

/*
 * These run the real Auth.js, not a mock: the bug they guard against is that
 * Auth.js answers every session read with a Set-Cookie holding the session the
 * request carried. A prefetch answered just after "I accept" then put the old
 * session back and sent the user to /legal/accept again.
 */

const { SECRET, requestHeaders, writtenCookies } = vi.hoisted(() => {
    const secret = 'unit-test-secret';

    // NextAuth() reads these when `@/auth` is imported, before any beforeEach runs.
    vi.stubEnv('AUTH_SECRET', secret);
    vi.stubEnv('AUTH_TRUST_HOST', 'true');

    return { SECRET: secret, requestHeaders: { current: new Headers() }, writtenCookies: new Map<string, string>() };
});

// What `updateSession` reads and writes inside a server action.
vi.mock('next/headers', () => ({
    headers: async () => requestHeaders.current,
    cookies: async () => ({ set: (name: string, value: string) => writtenCookies.set(name, value) }),
}));

const ORIGIN = 'http://localhost:3030';
const COOKIE = 'authjs.session-token';
const MINUTE_MS = 60_000;

function djangoJwt(claims: Record<string, unknown>): string {
    const part = (value: unknown) => Buffer.from(JSON.stringify(value)).toString('base64url');

    return `${part({ alg: 'HS256' })}.${part(claims)}.signature`;
}

async function sessionCookie(overrides: Record<string, unknown> = {}): Promise<string> {
    const value = await encode({
        secret: SECRET,
        salt: COOKIE,
        token: {
            userId: '42',
            email: 'kwame@example.com',
            username: 'kwame',
            isStaff: false,
            accessToken: 'access-1',
            refreshToken: 'refresh-1',
            accessTokenExpires: Date.now() + 20 * MINUTE_MS,
            termsNeedsAcceptance: true,
            ...overrides,
        },
    });

    return `${COOKIE}=${value}`;
}

function sessionSetCookies(response: Response): string[] {
    return response.headers.getSetCookie().filter((cookie) => cookie.startsWith(COOKIE));
}

function readSession(value: string) {
    return decode({ secret: SECRET, salt: COOKIE, token: value });
}

const fetchMock = vi.fn<typeof fetch>();

/** Django's answer to a token refresh. */
function refreshedTokens(claims: Record<string, unknown> = {}): Response {
    const access = djangoJwt({
        exp: Math.floor((Date.now() + 30 * MINUTE_MS) / 1000),
        user_id: 42,
        email: 'kwame@example.com',
        username: 'kwame',
        terms_needs_acceptance: true,
        ...claims,
    });

    return Response.json({ access, refresh: 'refresh-2' });
}

/** The headers Next.js gives server code; without the protocol Auth.js looks for the `__Secure-` cookie. */
function nextHeaders(cookie: string): Headers {
    return new Headers({ host: 'localhost:3030', 'x-forwarded-proto': 'http', cookie });
}

async function send(path: string, cookie: string): Promise<Response> {
    const request = new NextRequest(`${ORIGIN}${path}`, { headers: nextHeaders(cookie) });

    return (path.startsWith('/api/auth/') ? await GET(request) : await proxy(request)) as Response;
}

beforeEach(() => {
    vi.stubEnv('NODE_ENV', 'test');
    vi.stubEnv('FRONTEND_PORT', '3030');
    vi.stubEnv('SITE_URL', ORIGIN);
    vi.stubEnv('API_URL', 'http://django.test/api/v1');
    vi.stubEnv('AUTH_SECRET', SECRET);
    vi.stubGlobal('fetch', fetchMock);
    vi.spyOn(console, 'info').mockImplementation(() => undefined);
    resetRuntimeConfigForTests();
    resetRefreshCacheForTests();
    writtenCookies.clear();
});

afterEach(() => {
    fetchMock.mockReset();
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    resetRuntimeConfigForTests();
});

const READS = ['/legal/terms', '/account/profile', '/api/auth/session'];

describe('session reads', () => {
    it.each(READS)('%s does not write back the session it was sent', async (path) => {
        const response = await send(path, await sessionCookie());

        expect(sessionSetCookies(response)).toEqual([]);
    });

    it('still gates a user who has not accepted the Terms', async () => {
        const response = await send('/account/profile', await sessionCookie());

        expect(response.status).toBe(307);
        expect(response.headers.get('location')).toBe(`${ORIGIN}/legal/accept?callbackUrl=%2Faccount%2Fprofile`);
    });

    it('still returns the session to the browser', async () => {
        const response = await send('/api/auth/session', await sessionCookie());

        expect(await response.json()).toMatchObject({ user: { username: 'kwame' }, termsNeedsAcceptance: true });
    });

    it('tells the browser only whether the member is an adult and may choose analytics, and follows Django on a refresh', async () => {
        const old = await send('/api/auth/session', await sessionCookie());

        // A session from before the flag: not known, so no.
        expect((await old.json()).user).toMatchObject({ isAdult: false, mayChooseAnalytics: false });

        for (const [age, isAdult, mayChooseAnalytics] of [[18, true, true], [17, false, true], [14, false, false]] as const) {
            resetRefreshCacheForTests();
            fetchMock.mockResolvedValueOnce(refreshedTokens({ age_verification: { age } }));

            const response = await send('/api/auth/session', await sessionCookie({ isAdult: !isAdult, mayChooseAnalytics: !mayChooseAnalytics, accessTokenExpires: Date.now() }));
            const body = await response.json();

            expect(body.user).toMatchObject({ isAdult, mayChooseAnalytics });
            expect(JSON.stringify(body)).not.toMatch(/"age/);
        }
    });

    it.each(READS)('%s writes the session when the Django tokens were refreshed', async (path) => {
        fetchMock.mockResolvedValueOnce(refreshedTokens());

        const response = await send(path, await sessionCookie({ accessTokenExpires: Date.now() + 1000 }));
        const [written] = sessionSetCookies(response);

        expect(await readSession(written.split(';')[0].slice(COOKIE.length + 1))).toMatchObject({
            refreshToken: 'refresh-2',
        });
    });

    it.each(READS)('%s clears the session when Django rejects the refresh token', async (path) => {
        fetchMock.mockResolvedValueOnce(new Response('{}', { status: 401 }));

        const response = await send(path, await sessionCookie({ accessTokenExpires: Date.now() + 1000 }));

        expect(sessionSetCookies(response)).toEqual([expect.stringMatching(/^authjs\.session-token=;.*Max-Age=0/)]);
    });

    it('clears a session cookie it cannot decrypt', async () => {
        vi.spyOn(console, 'error').mockImplementation(() => undefined);

        const response = await send('/legal/terms', `${COOKIE}=not-a-session`);

        expect(sessionSetCookies(response)).toEqual([expect.stringMatching(/^authjs\.session-token=;.*Max-Age=0/)]);
    });
});

describe('session updates', () => {
    it.each<[string, SessionUpdate, Record<string, unknown>]>([
        ['a Terms acceptance', { termsNeedsAcceptance: false }, { termsNeedsAcceptance: false }],
        ['a username change', { username: 'ama' }, { username: 'ama' }],
    ])('%s is written', async (_label, update, expected) => {
        requestHeaders.current = nextHeaders(await sessionCookie());

        await updateSession(update);

        expect(await readSession(writtenCookies.get(COOKIE) ?? '')).toMatchObject({ refreshToken: 'refresh-1', ...expected });
        expect(fetchMock).not.toHaveBeenCalled();
    });

    // Otherwise the update would write back a refresh token another request has already spent.
    it.each<[string, SessionUpdate, Record<string, unknown>]>([
        ['a Terms acceptance', { termsNeedsAcceptance: false }, { termsNeedsAcceptance: false }],
        ['a username change', { username: 'ama' }, { username: 'ama' }],
    ])('%s keeps tokens another request refreshed meanwhile', async (_label, update, expected) => {
        const cookie = await sessionCookie({ accessTokenExpires: Date.now() + 1000 });

        fetchMock.mockResolvedValueOnce(refreshedTokens());
        await send('/legal/terms', cookie);
        requestHeaders.current = nextHeaders(cookie);
        await updateSession(update);

        expect(await readSession(writtenCookies.get(COOKIE) ?? '')).toMatchObject({ refreshToken: 'refresh-2', ...expected });
        expect(fetchMock).toHaveBeenCalledTimes(1);
    });
});

/** What the browser's `update(data)` from next-auth/react sends: a CSRF token, then the payload. */
async function browserUpdate(data: unknown, cookie: string): Promise<Response> {
    const csrf = await send('/api/auth/csrf', cookie);
    const { csrfToken } = (await csrf.json()) as { csrfToken: string };
    const csrfCookie = csrf.headers.getSetCookie().map((value) => value.split(';')[0]);
    const headers = nextHeaders([cookie, ...csrfCookie].join('; '));

    headers.set('content-type', 'application/json');

    return POST(
        new NextRequest(`${ORIGIN}/api/auth/session`, {
            method: 'POST',
            headers,
            body: JSON.stringify({ csrfToken, data }),
        }),
    );
}

// Django does not block API calls from users who have not accepted the Terms, so the session flag is the gate.
describe('session updates sent by the browser', () => {
    it.each([
        ['the Terms flag', { termsNeedsAcceptance: false }],
        ['the username', { user: { username: 'ama' } }],
        ['both', { termsNeedsAcceptance: false, user: { username: 'ama' } }],
    ])('cannot change %s', async (_label, data) => {
        const response = await browserUpdate(data, await sessionCookie());

        // 200 with a session: the CSRF check passed, and the payload was ignored rather than never read.
        expect(response.status).toBe(200);
        expect(await response.json()).toMatchObject({ user: { username: 'kwame' }, termsNeedsAcceptance: true });

        const [written] = sessionSetCookies(response);
        const value = written.split(';')[0];

        expect(await readSession(value.slice(COOKIE.length + 1))).toMatchObject({
            username: 'kwame',
            termsNeedsAcceptance: true,
            refreshToken: 'refresh-1',
        });
        expect((await send('/account/profile', value)).headers.get('location')).toContain('/legal/accept');
    });
});

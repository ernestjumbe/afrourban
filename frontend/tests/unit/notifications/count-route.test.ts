// @vitest-environment node
import { encode } from 'next-auth/jwt';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

import { GET } from '@/app/api/notifications/count/route';
import { resetRuntimeConfigForTests } from '@/lib/env';
import { config } from '@/proxy';

const mocks = vi.hoisted(() => ({ cookies: vi.fn(), redirect: vi.fn() }));
vi.mock('next/headers', () => ({ cookies: mocks.cookies, headers: vi.fn() }));
vi.mock('next/navigation', () => ({ redirect: mocks.redirect }));
// Next.js needs this for its own request handling, not the route.
vi.mock('@/auth', () => ({ auth: vi.fn(() => vi.fn()), isAuthConfigured: vi.fn() }));

const SECRET = 'a-test-secret-that-is-long-enough-to-use';
const COOKIE = 'authjs.session-token';
const fetchMock = vi.fn();
const setCookie = vi.fn();

async function signIn(expiresIn: number) {
    const token = { accessToken: 'access', refreshToken: 'refresh', accessTokenExpires: Date.now() + expiresIn };
    const value = await encode({ secret: SECRET, salt: COOKIE, token });

    mocks.cookies.mockResolvedValue({ getAll: () => [{ name: COOKIE, value }], toString: () => `${COOKIE}=${value}`, set: setCookie });
}

beforeEach(() => {
    vi.clearAllMocks();
    vi.stubEnv('AUTH_SECRET', SECRET);
    vi.stubEnv('API_URL', 'http://api.test/api/v1');
    vi.stubEnv('FRONTEND_PORT', '3030');
    vi.stubEnv('SITE_URL', 'http://localhost:3030');
    vi.stubGlobal('fetch', fetchMock);
    fetchMock.mockReset().mockResolvedValue(Response.json({ count: 3 }));
    resetRuntimeConfigForTests();
});

afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    resetRuntimeConfigForTests();
});

it('returns the number, which nothing may keep', async () => {
    await signIn(600_000);

    const response = await GET();

    expect(await response.json()).toEqual({ count: 3 });
    expect(response.headers.get('Cache-Control')).toBe('no-store');
    expect(fetchMock).toHaveBeenCalledExactlyOnceWith(
        'http://api.test/api/v1/notifications/unread-count/',
        expect.objectContaining({ headers: expect.objectContaining({ Authorization: 'Bearer access' }) }),
    );
});

it('neither refreshes an expired login nor sets a cookie', async () => {
    await signIn(-1_000);

    const response = await GET();

    expect(response.status).toBe(204);
    expect(response.headers.get('Set-Cookie')).toBeNull();
    expect(setCookie).not.toHaveBeenCalled();
    // No request at all: not for the number, and not for new tokens.
    expect(fetchMock).not.toHaveBeenCalled();
});

it.each([
    ['refuses', () => Promise.resolve(new Response(null, { status: 401 }))],
    ['fails', () => Promise.resolve(new Response(null, { status: 503 }))],
    ['is away', () => Promise.reject(new Error('offline'))],
    ['answers something else', () => Promise.resolve(Response.json({ count: 'many' }))],
])('answers 204 when Django %s, and never goes to the login', async (_name, reply) => {
    await signIn(600_000);
    fetchMock.mockImplementation(reply);

    expect((await GET()).status).toBe(204);
    expect(mocks.redirect).not.toHaveBeenCalled();
});

it('answers 204 to a signed-out visitor', async () => {
    mocks.cookies.mockResolvedValue({ getAll: () => [], toString: () => '' });

    expect((await GET()).status).toBe(204);
});

it('is not behind the proxy, which would refresh the login', () => {
    const matches = (path: string) => new RegExp(`^${config.matcher[0]}$`).test(path);

    expect(matches('/api/notifications/count')).toBe(false);
    expect(matches('/notifications')).toBe(true);
});

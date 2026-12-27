// @vitest-environment node
import { encode } from 'next-auth/jwt';
import { afterEach, expect, it, vi } from 'vitest';

import { refreshTokens } from '@/lib/auth/django';
import { getDjangoAccessToken, peekDjangoAccessToken } from '@/lib/auth/session-token';
import { resetRuntimeConfigForTests } from '@/lib/env';

const mocks = vi.hoisted(() => ({ cookies: vi.fn() }));

vi.mock('next/headers', () => ({ cookies: mocks.cookies }));
vi.mock('@/lib/auth/django', () => ({ refreshTokens: vi.fn() }));

afterEach(() => {
    vi.unstubAllEnvs();
    resetRuntimeConfigForTests();
});

it('reads the cookies even without a secret, so pages are not prerendered signed out', async () => {
    vi.stubEnv('AUTH_SECRET', undefined);
    vi.stubEnv('FRONTEND_PORT', '3030');
    vi.stubEnv('SITE_URL', 'http://localhost:3030');
    resetRuntimeConfigForTests();
    mocks.cookies.mockResolvedValue({ getAll: () => [], toString: () => '' });

    expect(await getDjangoAccessToken()).toBeNull();
    expect(mocks.cookies).toHaveBeenCalledOnce();
});

const SECRET = 'a-test-secret-that-is-long-enough-to-use';
const COOKIE = 'authjs.session-token';

async function signIn(accessTokenExpires: number) {
    vi.stubEnv('AUTH_SECRET', SECRET);
    vi.stubEnv('FRONTEND_PORT', '3030');
    vi.stubEnv('SITE_URL', 'http://localhost:3030');
    resetRuntimeConfigForTests();

    const value = await encode({ secret: SECRET, salt: COOKIE, token: { accessToken: 'access', refreshToken: 'refresh', accessTokenExpires } });

    mocks.cookies.mockResolvedValue({ getAll: () => [{ name: COOKIE, value }], toString: () => `${COOKIE}=${value}` });
}

it('peeks at a valid token', async () => {
    await signIn(Date.now() + 600_000);

    expect(await peekDjangoAccessToken()).toBe('access');
    expect(await getDjangoAccessToken()).toBe('access');
    expect(refreshTokens).not.toHaveBeenCalled();
});

it('never refreshes when it peeks, unlike a page', async () => {
    await signIn(Date.now() + 10_000);
    vi.mocked(refreshTokens).mockResolvedValue({ status: 'unavailable' });

    expect(await peekDjangoAccessToken()).toBeNull();
    expect(refreshTokens).not.toHaveBeenCalled();

    expect(await getDjangoAccessToken()).toBeNull();
    expect(refreshTokens).toHaveBeenCalledExactlyOnceWith('refresh');
});

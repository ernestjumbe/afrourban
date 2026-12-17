// @vitest-environment node
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
    getToken: vi.fn(),
    headers: vi.fn(),
    redirect: vi.fn((url: string) => {
        throw new Error(`NEXT_REDIRECT ${url}`);
    }),
}));

vi.mock('next-auth/jwt', () => ({ getToken: mocks.getToken }));
vi.mock('next/headers', () => ({ headers: mocks.headers }));
vi.mock('next/navigation', () => ({ redirect: mocks.redirect }));

import { getAccessToken, readAccessToken } from '@/lib/api/access-token';

describe('access token', () => {
    beforeEach(() => {
        vi.stubEnv('AUTH_SECRET', 'test-secret');
        mocks.getToken.mockReset();
        mocks.headers.mockResolvedValue(new Headers({ 'x-afrourban-pathname': '/account/profile' }));
    });

    it('returns a live token from the insecure cookie when no secure cookie exists', async () => {
        mocks.getToken
            .mockResolvedValueOnce(null)
            .mockResolvedValueOnce({ accessToken: 'live', accessTokenExpires: Date.now() + 60_000 });

        await expect(readAccessToken()).resolves.toBe('live');
        expect(mocks.getToken).toHaveBeenCalledWith(expect.objectContaining({ secret: 'test-secret', secureCookie: true }));
    });

    it('treats an expired token as missing', async () => {
        mocks.getToken.mockResolvedValue({ accessToken: 'old', accessTokenExpires: Date.now() - 1 });

        await expect(readAccessToken()).resolves.toBeNull();
    });

    it('returns null without AUTH_SECRET', async () => {
        vi.stubEnv('AUTH_SECRET', '');

        await expect(readAccessToken()).resolves.toBeNull();
        expect(mocks.getToken).not.toHaveBeenCalled();
    });

    it('redirects to login with the current path when there is no session', async () => {
        mocks.getToken.mockResolvedValue(null);

        await expect(getAccessToken()).rejects.toThrow('NEXT_REDIRECT /login?callbackUrl=%2Faccount%2Fprofile');
    });
});

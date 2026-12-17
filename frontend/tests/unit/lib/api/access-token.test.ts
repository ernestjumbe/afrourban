// @vitest-environment node
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
    getDjangoAccessToken: vi.fn(),
    headers: vi.fn(),
    redirect: vi.fn((url: string) => {
        throw new Error(`NEXT_REDIRECT ${url}`);
    }),
}));

vi.mock('@/lib/auth/session-token', () => ({ getDjangoAccessToken: mocks.getDjangoAccessToken }));
vi.mock('next/headers', () => ({ headers: mocks.headers }));
vi.mock('next/navigation', () => ({ redirect: mocks.redirect }));

import { getAccessToken, readAccessToken } from '@/lib/api/access-token';

describe('access token', () => {
    beforeEach(() => {
        mocks.getDjangoAccessToken.mockReset();
        mocks.headers.mockResolvedValue(new Headers({ 'x-afrourban-pathname': '/account/profile' }));
    });

    it('returns the token read from the session cookie', async () => {
        mocks.getDjangoAccessToken.mockResolvedValue('live');

        await expect(readAccessToken()).resolves.toBe('live');
        await expect(getAccessToken()).resolves.toBe('live');
    });

    it('redirects to login with the current path when there is no usable session', async () => {
        mocks.getDjangoAccessToken.mockResolvedValue(null);

        await expect(getAccessToken()).rejects.toThrow('NEXT_REDIRECT /login?callbackUrl=%2Faccount%2Fprofile');
    });
});

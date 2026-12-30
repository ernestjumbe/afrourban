import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
    decodeAccessClaims,
    fetchPasskeyLoginOptions,
    loginWithPassword,
    logout,
    refreshTokens,
    resetRefreshCacheForTests,
} from '@/lib/auth/django';
import { resetRuntimeConfigForTests } from '@/lib/env';

const API_URL = 'http://django.test/api/v1';

function makeJwt(claims: Record<string, unknown>): string {
    const encode = (value: unknown) => Buffer.from(JSON.stringify(value)).toString('base64url');

    return `${encode({ alg: 'HS256' })}.${encode(claims)}.signature`;
}

function jsonResponse(body: unknown, status = 200): Response {
    return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

const access = makeJwt({ exp: 2_000_000_000, user_id: 42, email: 'kwame@example.com', username: 'kwame', is_staff: true });

describe('django auth client', () => {
    const fetchMock = vi.fn<typeof fetch>();

    beforeEach(() => {
        vi.stubEnv('NODE_ENV', 'test');
        vi.stubEnv('FRONTEND_PORT', '3030');
        vi.stubEnv('SITE_URL', 'http://localhost:3030');
        vi.stubEnv('API_URL', API_URL);
        vi.stubGlobal('fetch', fetchMock);
        vi.spyOn(console, 'info').mockImplementation(() => undefined);
        resetRuntimeConfigForTests();
        resetRefreshCacheForTests();
    });

    afterEach(() => {
        fetchMock.mockReset();
        vi.unstubAllEnvs();
        vi.unstubAllGlobals();
        vi.restoreAllMocks();
        resetRuntimeConfigForTests();
    });

    it('reads identity and expiry from the access token claims', () => {
        expect(decodeAccessClaims(access)).toEqual({
            exp: 2_000_000_000,
            user_id: '42',
            email: 'kwame@example.com',
            username: 'kwame',
            is_staff: true,
            terms_needs_acceptance: false,
        });
        expect(decodeAccessClaims('not-a-jwt')).toBeNull();
        expect(decodeAccessClaims(makeJwt({ exp: 1 }))).toBeNull();
    });

    it('exchanges email and password for a session token set', async () => {
        fetchMock.mockResolvedValueOnce(jsonResponse({ access, refresh: 'refresh-1', user: { id: 42 } }));

        const result = await loginWithPassword('kwame@example.com', 'secret-pass');

        expect(fetchMock).toHaveBeenCalledWith(
            `${API_URL}/auth/token/`,
            expect.objectContaining({
                method: 'POST',
                body: JSON.stringify({ email: 'kwame@example.com', password: 'secret-pass' }),
            }),
        );
        expect(result).toEqual({
            ok: true,
            data: {
                accessToken: access,
                refreshToken: 'refresh-1',
                accessTokenExpires: 2_000_000_000_000,
                userId: '42',
                email: 'kwame@example.com',
                username: 'kwame',
                isStaff: true,
                termsNeedsAcceptance: false,
                isAdult: false,
                mayChooseAnalytics: false,
            },
        });
    });

    it.each([
        ['18', { age: 18, status: 'self_declared' }, true, true],
        ['17', { age: 17, status: 'self_declared' }, false, true],
        ['15', { age: 15, status: 'self_declared' }, false, true],
        ['14', { age: 14, status: 'self_declared' }, false, false],
        ['no date of birth', undefined, false, false],
        ['an unexpected claim', { age: 'old' }, false, false],
    ])('says whether the member is an adult and may choose analytics: %s', async (_who, age_verification, isAdult, mayChooseAnalytics) => {
        const token = makeJwt({ exp: 2_000_000_000, user_id: 42, email: 'kwame@example.com', age_verification });

        fetchMock.mockResolvedValueOnce(jsonResponse({ access: token, refresh: 'refresh-1' }));

        expect(await loginWithPassword('kwame@example.com', 'secret-pass')).toMatchObject({ ok: true, data: { isAdult, mayChooseAnalytics } });
    });

    it.each([
        [401, { code: 'no_active_account' }, 'invalid_credentials'],
        [401, { code: 'email_not_verified' }, 'email_not_verified'],
        [401, { detail: 'unrecognised' }, 'invalid_credentials'],
        [429, { detail: 'slow down' }, 'rate_limited'],
        [503, { detail: 'down' }, 'unavailable'],
    ] as const)('maps a %i problem response %j to %s', async (status, body, code) => {
        fetchMock.mockResolvedValueOnce(jsonResponse(body, status));

        expect(await loginWithPassword('kwame@example.com', 'wrong')).toEqual({ ok: false, code });
    });

    it('reports an unreachable API and a missing API_URL distinctly', async () => {
        fetchMock.mockRejectedValueOnce(new TypeError('fetch failed'));
        expect(await loginWithPassword('kwame@example.com', 'x')).toEqual({ ok: false, code: 'unavailable' });

        vi.stubEnv('API_URL', undefined);
        resetRuntimeConfigForTests();
        expect(await loginWithPassword('kwame@example.com', 'x')).toEqual({ ok: false, code: 'configuration' });
    });

    it('rejects a token response whose access token carries no usable claims', async () => {
        fetchMock.mockResolvedValueOnce(jsonResponse({ access: 'garbage', refresh: 'refresh-1' }));

        expect(await loginWithPassword('kwame@example.com', 'x')).toEqual({ ok: false, code: 'unavailable' });
    });

    it('returns passkey challenge options', async () => {
        fetchMock.mockResolvedValueOnce(jsonResponse({ challenge_id: 'abc', options: { challenge: 'Y2hhbGxlbmdl', rpId: 'localhost' } }));

        expect(await fetchPasskeyLoginOptions()).toEqual({
            ok: true,
            data: { challengeId: 'abc', options: { challenge: 'Y2hhbGxlbmdl', rpId: 'localhost' } },
        });
    });

    it('spends a rotating refresh token only once for concurrent callers', async () => {
        const rotated = makeJwt({ exp: 2_000_000_100, user_id: 42, email: 'kwame@example.com' });

        fetchMock.mockResolvedValue(jsonResponse({ access: rotated, refresh: 'refresh-2' }));

        const [first, second] = await Promise.all([refreshTokens('refresh-1'), refreshTokens('refresh-1')]);

        expect(fetchMock).toHaveBeenCalledTimes(1);
        expect(first).toEqual(second);
        expect(first).toMatchObject({ status: 'refreshed', tokens: { refreshToken: 'refresh-2', isStaff: false, username: '' } });
    });

    it('ends the session when Django rejects the refresh token, but not on an outage', async () => {
        fetchMock.mockResolvedValueOnce(jsonResponse({ code: 'token_not_valid' }, 401));
        expect(await refreshTokens('blacklisted')).toEqual({ status: 'invalid' });

        fetchMock.mockRejectedValueOnce(new TypeError('fetch failed'));
        expect(await refreshTokens('refresh-9')).toEqual({ status: 'unavailable' });

        // An outage is not cached, so the next request retries.
        fetchMock.mockResolvedValueOnce(jsonResponse({ access, refresh: 'refresh-10' }));
        expect(await refreshTokens('refresh-9')).toMatchObject({ status: 'refreshed' });
    });

    it('refreshes an expired access token before blacklisting on logout', async () => {
        fetchMock
            .mockResolvedValueOnce(jsonResponse({ code: 'token_not_valid' }, 401))
            .mockResolvedValueOnce(jsonResponse({ access, refresh: 'refresh-2' }))
            .mockResolvedValueOnce(new Response(null, { status: 205 }));

        await logout('expired-access', 'refresh-1');

        expect(fetchMock).toHaveBeenCalledTimes(3);
        expect(fetchMock.mock.calls[2]).toEqual([
            `${API_URL}/auth/logout/`,
            expect.objectContaining({
                body: JSON.stringify({ refresh: 'refresh-2' }),
                headers: expect.objectContaining({ Authorization: `Bearer ${access}` }),
            }),
        ]);
    });
});

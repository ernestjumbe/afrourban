import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { acceptTerms, decodeAccessClaims, resetRefreshCacheForTests } from '@/lib/auth/django';
import { buildTermsAcceptUrl, isTermsGateExemptPath } from '@/lib/auth/terms-gate';
import { resetRuntimeConfigForTests } from '@/lib/env';

const API_URL = 'http://django.test/api/v1';

function makeJwt(claims: Record<string, unknown>): string {
    const encode = (value: unknown) => Buffer.from(JSON.stringify(value)).toString('base64url');

    return `${encode({ alg: 'HS256' })}.${encode(claims)}.signature`;
}

describe('terms gate paths', () => {
    it.each(['/legal/accept', '/legal/terms', '/login', '/registration', '/registration/email-verification', '/api/auth/session'])(
        'lets %s through',
        (path) => {
            expect(isTermsGateExemptPath(path)).toBe(true);
        },
    );

    it.each(['/', '/account', '/events', '/legalese', '/logins'])('gates %s', (path) => {
        expect(isTermsGateExemptPath(path)).toBe(false);
    });

    it('builds an accept URL that returns to the original path', () => {
        const url = buildTermsAcceptUrl('http://localhost:3030', '/events', '?page=2');

        expect(url.pathname).toBe('/legal/accept');
        expect(url.searchParams.get('callbackUrl')).toBe('/events?page=2');
    });
});

describe('terms claim and acceptance client', () => {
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

    it('reads terms_needs_acceptance from the access token', () => {
        const token = makeJwt({ exp: 2_000_000_000, user_id: 1, email: 'a@example.com', terms_needs_acceptance: true });

        expect(decodeAccessClaims(token)?.terms_needs_acceptance).toBe(true);
    });

    it('posts the version with the access token', async () => {
        fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ version: '2.0' }), { status: 201 }));

        expect(await acceptTerms('2.0', { accessToken: 'access-1', refreshToken: 'refresh-1' })).toEqual({ ok: true, data: null });
        expect(fetchMock).toHaveBeenCalledWith(
            `${API_URL}/legal/terms/accept/`,
            expect.objectContaining({
                method: 'POST',
                body: JSON.stringify({ version: '2.0' }),
                headers: expect.objectContaining({ Authorization: 'Bearer access-1' }),
            }),
        );
    });

    it('maps a 409 to terms_version_outdated', async () => {
        fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ code: 'terms_version_outdated' }), { status: 409 }));

        expect(await acceptTerms('1.0', { accessToken: 'a', refreshToken: 'r' })).toEqual({
            ok: false,
            code: 'terms_version_outdated',
        });
    });

    it('refreshes once and retries when the access token expired', async () => {
        const fresh = makeJwt({ exp: 2_000_000_000, user_id: 1, email: 'a@example.com' });

        fetchMock
            .mockResolvedValueOnce(new Response('{}', { status: 401 }))
            .mockResolvedValueOnce(new Response(JSON.stringify({ access: fresh, refresh: 'refresh-2' }), { status: 200 }))
            .mockResolvedValueOnce(new Response('{}', { status: 201 }));

        expect(await acceptTerms('1.0', { accessToken: 'old', refreshToken: 'refresh-1' })).toEqual({ ok: true, data: null });
        expect(fetchMock).toHaveBeenLastCalledWith(
            `${API_URL}/legal/terms/accept/`,
            expect.objectContaining({ headers: expect.objectContaining({ Authorization: `Bearer ${fresh}` }) }),
        );
    });

    it('reports an unreachable API', async () => {
        fetchMock.mockRejectedValueOnce(new TypeError('fetch failed'));

        expect(await acceptTerms('1.0', { accessToken: 'a', refreshToken: 'r' })).toEqual({ ok: false, code: 'unavailable' });
    });
});

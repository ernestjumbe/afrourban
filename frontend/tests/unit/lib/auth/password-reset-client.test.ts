import { beforeEach, describe, expect, it, vi } from 'vitest';

import { confirmPasswordReset, requestPasswordReset } from '@/lib/auth/django';
import { resetRuntimeConfigForTests } from '@/lib/env';

const API_URL = 'http://django.test/api/v1';
const INPUT = { token: 'MQ:abc-def', password: 'Fresh-Loom-1', passwordConfirm: 'Fresh-Loom-1' };

function jsonResponse(body: unknown, status = 200): Response {
    return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

describe('password reset Django client', () => {
    const fetchMock = vi.fn<typeof fetch>();

    beforeEach(() => {
        vi.stubEnv('NODE_ENV', 'test');
        vi.stubEnv('FRONTEND_PORT', '3030');
        vi.stubEnv('SITE_URL', 'http://localhost:3030');
        vi.stubEnv('API_URL', API_URL);
        vi.stubGlobal('fetch', fetchMock);
        vi.spyOn(console, 'info').mockImplementation(() => undefined);
        fetchMock.mockReset();
        resetRuntimeConfigForTests();
    });

    it('requests a link for an address', async () => {
        fetchMock.mockResolvedValue(jsonResponse({ detail: 'sent' }));

        expect(await requestPasswordReset('ama@example.com')).toEqual({ ok: true, data: true });

        const [url, init] = fetchMock.mock.calls[0]!;
        expect(url).toBe(`${API_URL}/auth/password/reset/`);
        expect(JSON.parse(String(init?.body))).toEqual({ email: 'ama@example.com' });
    });

    it('sends the new password with the names Django expects', async () => {
        fetchMock.mockResolvedValue(jsonResponse({ detail: 'changed' }));

        expect(await confirmPasswordReset(INPUT)).toEqual({ ok: true, data: true });

        const [url, init] = fetchMock.mock.calls[0]!;
        expect(url).toBe(`${API_URL}/auth/password/reset/confirm/`);
        expect(JSON.parse(String(init?.body))).toEqual({
            token: 'MQ:abc-def',
            password: 'Fresh-Loom-1',
            password_confirm: 'Fresh-Loom-1',
        });
    });

    it('passes field errors through', async () => {
        fetchMock.mockResolvedValue(jsonResponse({ status: 400, errors: { token: ['Expired.'] } }, 400));

        expect(await confirmPasswordReset(INPUT)).toMatchObject({
            ok: false,
            code: 'rejected',
            problem: { errors: { token: ['Expired.'] } },
        });
    });

    it('reports an unreachable Django', async () => {
        fetchMock.mockRejectedValue(new TypeError('fetch failed'));

        expect(await requestPasswordReset('ama@example.com')).toEqual({ ok: false, code: 'unavailable' });
    });
});

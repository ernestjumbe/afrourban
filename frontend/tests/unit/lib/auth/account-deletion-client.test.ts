import { beforeEach, describe, expect, it, vi } from 'vitest';

import {
    cancelAccountDeletion,
    deleteOrganization,
    fetchAccountDeletionStatus,
    requestAccountDeletion,
} from '@/lib/auth/django';
import { resetRuntimeConfigForTests } from '@/lib/env';

const API_URL = 'http://django.test/api/v1';

function jsonResponse(body: unknown, status = 200): Response {
    return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

const STATUS = {
    can_delete: false,
    blockers: [{ code: 'owns_organizations', organizations: [{ id: 3, name: 'Alpha', event_count: 2, upcoming_event_count: 1 }] }],
    grace_days: 30,
    status: null,
    scheduled_purge_at: null,
};

describe('account deletion Django client', () => {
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

    it('fetches the status with the bearer token and no body', async () => {
        fetchMock.mockResolvedValue(jsonResponse(STATUS));

        expect(await fetchAccountDeletionStatus('tok')).toEqual({ ok: true, data: STATUS });

        const [url, init] = fetchMock.mock.calls[0]!;
        expect(url).toBe(`${API_URL}/auth/account/deletion/`);
        expect(init).toMatchObject({ method: 'GET', headers: { Authorization: 'Bearer tok' } });
        expect(init?.body).toBeUndefined();
    });

    it('reports a rejected token as unauthorized', async () => {
        fetchMock.mockResolvedValue(jsonResponse({ detail: 'Given token not valid' }, 401));

        expect(await fetchAccountDeletionStatus('tok')).toEqual({ ok: false, code: 'unauthorized' });
    });

    it('returns the scheduled purge date', async () => {
        fetchMock.mockResolvedValue(jsonResponse({ status: 'pending', scheduled_purge_at: '2027-01-12T03:00:00Z' }, 202));

        expect(await requestAccountDeletion('tok', { password: 'p', confirm: 'DELETE' })).toEqual({
            ok: true,
            data: { scheduledPurgeAt: '2027-01-12T03:00:00Z' },
        });
        expect(JSON.parse(String(fetchMock.mock.calls[0]![1]?.body))).toEqual({ password: 'p', confirm: 'DELETE' });
    });

    it('passes Problem Details through on a 400', async () => {
        fetchMock.mockResolvedValue(
            jsonResponse({ status: 400, detail: 'Validation failed', errors: { password: ['Incorrect password.'] } }, 400),
        );

        expect(await requestAccountDeletion('tok', { password: 'p', confirm: 'DELETE' })).toMatchObject({
            ok: false,
            code: 'rejected',
            status: 400,
            problem: { errors: { password: ['Incorrect password.'] } },
        });
    });

    it('cancels without an Authorization header', async () => {
        fetchMock.mockResolvedValue(jsonResponse({ status: 'cancelled' }));

        expect(await cancelAccountDeletion('abc')).toEqual({ ok: true, data: true });

        const init = fetchMock.mock.calls[0]![1];
        expect(init?.headers).not.toHaveProperty('Authorization');
    });

    it('deletes an organization with confirm_name and accepts 204', async () => {
        fetchMock.mockResolvedValue(new Response(null, { status: 204 }));

        expect(await deleteOrganization('tok', { organizationId: 3, confirmName: 'Alpha' })).toEqual({ ok: true, data: true });

        const [url, init] = fetchMock.mock.calls[0]!;
        expect(url).toBe(`${API_URL}/organizations/3/`);
        expect(init?.method).toBe('DELETE');
        expect(JSON.parse(String(init?.body))).toEqual({ confirm_name: 'Alpha' });
    });

    it('treats network and server errors as unavailable', async () => {
        fetchMock.mockRejectedValueOnce(new TypeError('fetch failed'));
        expect(await cancelAccountDeletion('abc')).toEqual({ ok: false, code: 'unavailable' });

        fetchMock.mockResolvedValueOnce(jsonResponse({}, 503));
        expect(await cancelAccountDeletion('abc')).toEqual({ ok: false, code: 'unavailable' });
    });
});

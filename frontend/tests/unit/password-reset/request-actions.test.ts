import { beforeEach, describe, expect, it, vi } from 'vitest';

const requestPasswordReset = vi.hoisted(() => vi.fn());

vi.mock('@/lib/auth/django', () => ({ requestPasswordReset }));

import { UNAVAILABLE_MESSAGE } from '@/app/password-reset/_lib/schemas';
import { requestPasswordResetAction } from '@/app/password-reset/actions';

function submit(email?: string) {
    const formData = new FormData();

    if (email !== undefined) {
        formData.set('email', email);
    }

    return requestPasswordResetAction({ status: 'idle' }, formData);
}

describe('requestPasswordResetAction', () => {
    beforeEach(() => requestPasswordReset.mockReset());

    it('asks Django for a link', async () => {
        requestPasswordReset.mockResolvedValue({ ok: true, data: true });

        expect(await submit(' ama@example.com ')).toEqual({ status: 'sent' });
        expect(requestPasswordReset).toHaveBeenCalledWith('ama@example.com');
    });

    it.each([undefined, '', 'not-an-email'])('refuses %s without calling Django', async (email) => {
        expect(await submit(email)).toMatchObject({ status: 'error', emailErrors: [expect.any(String)] });
        expect(requestPasswordReset).not.toHaveBeenCalled();
    });

    it('shows an address that Django refuses under the field', async () => {
        requestPasswordReset.mockResolvedValue({ ok: false, code: 'rejected', status: 400, problem: {} });

        expect(await submit('ama@example.com')).toMatchObject({ emailErrors: ['Enter a valid email address.'] });
    });

    it.each(['unavailable', 'configuration', 'rate_limited'])('reports %s as unavailable and keeps the address', async (code) => {
        requestPasswordReset.mockResolvedValue({ ok: false, code });

        expect(await submit('ama@example.com')).toEqual({
            status: 'error',
            email: 'ama@example.com',
            message: UNAVAILABLE_MESSAGE,
        });
    });
});

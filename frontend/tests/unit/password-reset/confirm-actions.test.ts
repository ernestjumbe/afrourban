import { beforeEach, describe, expect, it, vi } from 'vitest';

const confirmPasswordReset = vi.hoisted(() => vi.fn());

vi.mock('@/lib/auth/django', () => ({ confirmPasswordReset }));

import { UNAVAILABLE_MESSAGE } from '@/app/password-reset/confirm/_lib/messages';
import { confirmPasswordResetAction } from '@/app/password-reset/confirm/actions';

const VALID = { token: 'MQ:abc-def', password: ' Fresh-Loom-1', password_confirm: ' Fresh-Loom-1' };

function submit(values: Record<string, string>) {
    const formData = new FormData();

    Object.entries(values).forEach(([name, value]) => formData.set(name, value));

    return confirmPasswordResetAction({ status: 'idle' }, formData);
}

describe('confirmPasswordResetAction', () => {
    beforeEach(() => confirmPasswordReset.mockReset());

    it('sets the password without trimming it', async () => {
        confirmPasswordReset.mockResolvedValue({ ok: true, data: true });

        expect(await submit(VALID)).toEqual({ status: 'changed' });
        expect(confirmPasswordReset).toHaveBeenCalledWith({
            token: 'MQ:abc-def',
            password: ' Fresh-Loom-1',
            passwordConfirm: ' Fresh-Loom-1',
        });
    });

    it.each(['', ' ', 'x'.repeat(201)])('refuses a missing or oversized token', async (token) => {
        expect(await submit({ ...VALID, token })).toEqual({ status: 'invalid-link' });
        expect(confirmPasswordReset).not.toHaveBeenCalled();
    });

    it.each([
        [{ password: 'short', password_confirm: 'short' }, 'password'],
        [{ password_confirm: 'Something-else' }, 'password_confirm'],
        [{ password_confirm: '' }, 'password_confirm'],
    ])('checks the passwords before calling Django', async (values, field) => {
        const state = await submit({ ...VALID, ...values });

        expect(state).toMatchObject({ status: 'error', fieldErrors: { [field]: [expect.any(String)] } });
        expect(confirmPasswordReset).not.toHaveBeenCalled();
    });

    it('shows password errors from Django under the field', async () => {
        confirmPasswordReset.mockResolvedValue({
            ok: false,
            code: 'rejected',
            status: 400,
            problem: { errors: { password: ['This password is too common.'] } },
        });

        expect(await submit(VALID)).toEqual({ status: 'error', fieldErrors: { password: ['This password is too common.'] } });
    });

    it('treats a token error as a link that no longer works', async () => {
        confirmPasswordReset.mockResolvedValue({
            ok: false,
            code: 'rejected',
            status: 400,
            problem: { errors: { token: ['Expired.'] } },
        });

        expect(await submit(VALID)).toEqual({ status: 'invalid-link' });
    });

    it('lets the member try again when Django is unavailable', async () => {
        confirmPasswordReset.mockResolvedValue({ ok: false, code: 'unavailable' });

        expect(await submit(VALID)).toEqual({ status: 'error', message: UNAVAILABLE_MESSAGE });
    });
});

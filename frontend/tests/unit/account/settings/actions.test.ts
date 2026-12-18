import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('@/lib/api/django-client', () => ({ djangoSend: vi.fn() }));
vi.mock('@/auth', () => ({ auth: vi.fn(), unstable_update: vi.fn() }));
vi.mock('next/cache', () => ({ revalidatePath: vi.fn() }));

import { revalidatePath } from 'next/cache';

import { changePassword, changeUsername } from '@/app/account/settings/actions';
import { unstable_update } from '@/auth';
import { djangoSend } from '@/lib/api/django-client';
import { initialFormState } from '@/lib/forms/form-state';

const send = vi.mocked(djangoSend);

function form(values: Record<string, string>): FormData {
    const data = new FormData();
    for (const [key, value] of Object.entries(values)) {
        data.set(key, value);
    }
    return data;
}

beforeEach(() => {
    vi.clearAllMocks();
});

describe('changeUsername', () => {
    it('updates the session, revalidates and reports the next allowed date', async () => {
        send.mockResolvedValue({
            ok: true,
            status: 200,
            data: { id: 7, username: 'new_name', cooldown_days: 7, next_allowed_at: '2026-12-24T10:00:00Z' },
        });

        const state = await changeUsername(initialFormState, form({ username: '  new_name ' }));

        expect(send).toHaveBeenCalledWith('PATCH', '/auth/username/', { username: 'new_name' }, expect.anything());
        expect(unstable_update).toHaveBeenCalledWith({ user: { username: 'new_name' } });
        expect(revalidatePath).toHaveBeenCalledWith('/account/settings');
        expect(state.status).toBe('success');
        expect(state.message).toBe('Username changed to new_name. You can change it again on 24 December 2026.');
        expect(state.values).toEqual({ username: 'new_name' });
    });

    it('puts the cooldown error on the username field', async () => {
        send.mockResolvedValue({
            ok: false,
            status: 400,
            fieldErrors: {},
            message: 'Username can be changed again at 2026-12-20T08:00:00.000000+00:00.',
            code: 'cooldown_active',
        });

        const state = await changeUsername(initialFormState, form({ username: 'other_name' }));

        expect(state.status).toBe('error');
        expect(state.fieldErrors?.username).toEqual(['You can change your username again on 20 December 2026.']);
        expect(state.values).toEqual({ username: 'other_name' });
        expect(unstable_update).not.toHaveBeenCalled();
    });

    it('maps the taken-username error to the field', async () => {
        send.mockResolvedValue({
            ok: false,
            status: 400,
            fieldErrors: { username: ['This username is already in use.'] },
            message: 'Please check the highlighted fields.',
        });

        const state = await changeUsername(initialFormState, form({ username: 'taken' }));

        expect(state.fieldErrors).toEqual({ username: ['This username is already in use.'] });
        expect(state.message).toBe('Please check the highlighted fields.');
    });

    it('does not call the API when validation fails', async () => {
        const state = await changeUsername(initialFormState, form({ username: '.x' }));

        expect(send).not.toHaveBeenCalled();
        expect(state.status).toBe('error');
        expect(state.fieldErrors?.username?.length).toBeGreaterThan(0);
    });
});

describe('changePassword', () => {
    const input = { old_password: 'Old-Secret-1', new_password: 'Brand-New-2', new_password_confirm: 'Brand-New-2' };

    it('posts the passwords and reports success', async () => {
        send.mockResolvedValue({ ok: true, status: 200, data: null });

        const state = await changePassword(initialFormState, form(input));

        expect(send).toHaveBeenCalledWith('POST', '/auth/password/change/', input);
        expect(state).toEqual({ status: 'success', message: 'Password changed.' });
        expect(JSON.stringify(state)).not.toContain('Secret');
        expect(JSON.stringify(state)).not.toContain('Brand-New');
    });

    it('maps a wrong current password to old_password', async () => {
        send.mockResolvedValue({
            ok: false,
            status: 400,
            fieldErrors: { old_password: ['Current password is incorrect.'] },
            message: 'Please check the highlighted fields.',
        });

        const state = await changePassword(initialFormState, form(input));

        expect(state.fieldErrors).toEqual({ old_password: ['Current password is incorrect.'] });
        expect(JSON.stringify(state)).not.toContain('Old-Secret');
        expect(JSON.stringify(state)).not.toContain('Brand-New');
    });

    it('maps Django validator and non-field errors', async () => {
        send.mockResolvedValue({
            ok: false,
            status: 400,
            fieldErrors: {
                new_password: ['This password is too common.'],
                non_field_errors: ['Something else went wrong.'],
            },
            message: 'Something else went wrong.',
        });

        const state = await changePassword(initialFormState, form(input));

        expect(state.fieldErrors).toEqual({ new_password: ['This password is too common.'] });
        expect(state.message).toBe('Something else went wrong.');
    });

    it('does not call the API on a mismatch and never echoes passwords', async () => {
        const state = await changePassword(
            initialFormState,
            form({ ...input, new_password_confirm: 'Different-3' }),
        );

        expect(send).not.toHaveBeenCalled();
        expect(state.fieldErrors?.new_password_confirm).toEqual(['Passwords do not match.']);
        expect(JSON.stringify(state)).not.toMatch(/Old-Secret|Brand-New|Different-3/);
    });
});

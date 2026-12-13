import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
    signOut: vi.fn(),
    isAuthConfigured: vi.fn(() => true),
    getDjangoAccessToken: vi.fn(),
    requestAccountDeletion: vi.fn(),
    deleteOrganization: vi.fn(),
    cancelAccountDeletion: vi.fn(),
    revalidatePath: vi.fn(),
}));

vi.mock('@/auth', () => ({ signOut: mocks.signOut, isAuthConfigured: mocks.isAuthConfigured }));
vi.mock('@/lib/auth/session-token', () => ({ getDjangoAccessToken: mocks.getDjangoAccessToken }));
vi.mock('@/lib/auth/django', () => ({
    requestAccountDeletion: mocks.requestAccountDeletion,
    deleteOrganization: mocks.deleteOrganization,
    cancelAccountDeletion: mocks.cancelAccountDeletion,
}));
vi.mock('next/cache', () => ({ revalidatePath: mocks.revalidatePath }));

import { cancelAccountDeletionAction } from '@/app/account-deletion/cancel/actions';
import { INVALID_LINK_MESSAGE, UNAVAILABLE_MESSAGE } from '@/app/account-deletion/cancel/_lib/messages';
import { deleteOrganizationAction, requestAccountDeletionAction } from '@/app/settings/account/actions';
import { parseDeletionFailure } from '@/app/settings/account/_lib/parse-errors';
import {
    DeleteAccountInputSchema,
    DeleteOrganizationInputSchema,
    organizationNameMatches,
} from '@/app/settings/account/_lib/schemas';
import { ACCOUNT_DELETION_SCHEDULED_REDIRECT, IDLE_STATE } from '@/app/settings/account/_lib/types';

function form(values: Record<string, string>): FormData {
    const formData = new FormData();

    for (const [key, value] of Object.entries(values)) {
        formData.set(key, value);
    }

    return formData;
}

function rejected(status: number, problem: Record<string, unknown>) {
    return { ok: false as const, code: 'rejected' as const, status, problem };
}

describe('account deletion schemas', () => {
    it('accepts a password with the exact word DELETE', () => {
        expect(DeleteAccountInputSchema.safeParse({ password: 'secret', confirm: 'DELETE' }).success).toBe(true);
    });

    it.each(['delete', 'DELETE ', '', 'yes'])('rejects the confirmation %j', (confirm) => {
        const result = DeleteAccountInputSchema.safeParse({ password: 'secret', confirm });

        expect(result.success).toBe(false);
    });

    it('requires a password', () => {
        expect(DeleteAccountInputSchema.safeParse({ password: '', confirm: 'DELETE' }).success).toBe(false);
    });

    it('coerces the organization id and requires a name', () => {
        expect(DeleteOrganizationInputSchema.parse({ organizationId: '7', confirmName: ' Kitchen ' })).toEqual({
            organizationId: 7,
            confirmName: 'Kitchen',
        });
        expect(DeleteOrganizationInputSchema.safeParse({ organizationId: '7', confirmName: '  ' }).success).toBe(false);
        expect(DeleteOrganizationInputSchema.safeParse({ organizationId: 'x', confirmName: 'Kitchen' }).success).toBe(false);
    });

    it('matches organization names ignoring case and extra spaces', () => {
        expect(organizationNameMatches('  alpha   kitchen ', 'Alpha Kitchen')).toBe(true);
        expect(organizationNameMatches('Alpha', 'Alpha Kitchen')).toBe(false);
        expect(organizationNameMatches('', '')).toBe(false);
    });
});

describe('parseDeletionFailure', () => {
    it('puts a wrong password on the password field', () => {
        expect(parseDeletionFailure(rejected(400, { errors: { password: ['Incorrect password.'] } }))).toEqual({
            status: 'error',
            fieldErrors: { password: ['Incorrect password.'] },
            formError: null,
        });
    });

    it('maps confirm_name onto confirmName', () => {
        const state = parseDeletionFailure(rejected(400, { errors: { confirm_name: ['Type the organization name exactly to confirm.'] } }));

        expect(state.fieldErrors).toEqual({ confirmName: ['Type the organization name exactly to confirm.'] });
    });

    it('turns deletion_blocked into a form message', () => {
        const state = parseDeletionFailure(rejected(400, { code: 'deletion_blocked', detail: 'Account deletion is blocked.' }));

        expect(state.fieldErrors).toEqual({});
        expect(state.formError).toMatch(/blocks deleting your account/);
    });

    it('uses Django detail for 403s and a generic message for unknown errors', () => {
        expect(parseDeletionFailure(rejected(403, { detail: 'Staff accounts are removed by a site administrator.' })).formError).toBe(
            'Staff accounts are removed by a site administrator.',
        );
        expect(parseDeletionFailure(rejected(400, {})).formError).toBe('Something went wrong. Please try again.');
        expect(parseDeletionFailure({ ok: false, code: 'unavailable' }).formError).toMatch(/could not reach/);
        expect(parseDeletionFailure({ ok: false, code: 'unauthorized' }).formError).toMatch(/Log in again/);
    });
});

describe('requestAccountDeletionAction', () => {
    beforeEach(() => {
        mocks.signOut.mockReset().mockResolvedValue(undefined);
        mocks.isAuthConfigured.mockReset().mockReturnValue(true);
        mocks.getDjangoAccessToken.mockReset().mockResolvedValue('access-token');
        mocks.requestAccountDeletion.mockReset();
    });

    it('validates before calling Django', async () => {
        const state = await requestAccountDeletionAction(IDLE_STATE, form({ password: 'secret', confirm: 'delete' }));

        expect(state).toMatchObject({ status: 'error', fieldErrors: { confirm: ['Type DELETE to confirm'] } });
        expect(mocks.requestAccountDeletion).not.toHaveBeenCalled();
    });

    it('schedules deletion and leaves signing out to the client', async () => {
        mocks.requestAccountDeletion.mockResolvedValue({ ok: true, data: { scheduledPurgeAt: '2027-01-12T00:00:00Z' } });

        const state = await requestAccountDeletionAction(IDLE_STATE, form({ password: 'secret', confirm: 'DELETE' }));

        expect(mocks.requestAccountDeletion).toHaveBeenCalledWith('access-token', { password: 'secret', confirm: 'DELETE' });
        // Server-side sign-out either leaves a stale header or races a page refresh.
        expect(mocks.signOut).not.toHaveBeenCalled();
        expect(state).toEqual({ status: 'scheduled', redirectTo: ACCOUNT_DELETION_SCHEDULED_REDIRECT });
    });

    it('returns Django field errors without signing out', async () => {
        mocks.requestAccountDeletion.mockResolvedValue(rejected(400, { errors: { password: ['Incorrect password.'] } }));

        const state = await requestAccountDeletionAction(IDLE_STATE, form({ password: 'nope', confirm: 'DELETE' }));

        expect(state).toMatchObject({ status: 'error', fieldErrors: { password: ['Incorrect password.'] } });
        expect(mocks.signOut).not.toHaveBeenCalled();
    });

    it('asks the user to log in again when there is no Django token', async () => {
        mocks.getDjangoAccessToken.mockResolvedValue(null);

        const state = await requestAccountDeletionAction(IDLE_STATE, form({ password: 'secret', confirm: 'DELETE' }));

        expect(state).toMatchObject({ status: 'error', formError: expect.stringMatching(/Log in again/) });
        expect(mocks.requestAccountDeletion).not.toHaveBeenCalled();
    });
});

describe('deleteOrganizationAction', () => {
    beforeEach(() => {
        mocks.isAuthConfigured.mockReset().mockReturnValue(true);
        mocks.getDjangoAccessToken.mockReset().mockResolvedValue('access-token');
        mocks.deleteOrganization.mockReset();
        mocks.revalidatePath.mockReset();
    });

    it('deletes and refreshes the settings page', async () => {
        mocks.deleteOrganization.mockResolvedValue({ ok: true, data: true });

        const state = await deleteOrganizationAction(IDLE_STATE, form({ organizationId: '7', confirmName: 'Alpha Kitchen' }));

        expect(mocks.deleteOrganization).toHaveBeenCalledWith('access-token', { organizationId: 7, confirmName: 'Alpha Kitchen' });
        expect(mocks.revalidatePath).toHaveBeenCalledWith('/settings/account');
        expect(state).toEqual({ status: 'success' });
    });

    it('maps a name mismatch onto the name field', async () => {
        mocks.deleteOrganization.mockResolvedValue(rejected(400, { errors: { confirm_name: ['Type the organization name exactly to confirm.'] } }));

        const state = await deleteOrganizationAction(IDLE_STATE, form({ organizationId: '7', confirmName: 'Alpha' }));

        expect(state).toMatchObject({ status: 'error', fieldErrors: { confirmName: ['Type the organization name exactly to confirm.'] } });
        expect(mocks.revalidatePath).not.toHaveBeenCalled();
    });
});

describe('cancelAccountDeletionAction', () => {
    beforeEach(() => {
        mocks.cancelAccountDeletion.mockReset();
    });

    it('cancels with the token', async () => {
        mocks.cancelAccountDeletion.mockResolvedValue({ ok: true, data: true });

        expect(await cancelAccountDeletionAction({ status: 'idle' }, form({ token: 'abc' }))).toEqual({ status: 'cancelled' });
        expect(mocks.cancelAccountDeletion).toHaveBeenCalledWith('abc');
    });

    it('shows one generic message for any rejected token', async () => {
        mocks.cancelAccountDeletion.mockResolvedValue(rejected(400, { code: 'deletion_link_invalid' }));

        expect(await cancelAccountDeletionAction({ status: 'idle' }, form({ token: 'abc' }))).toEqual({
            status: 'error',
            message: INVALID_LINK_MESSAGE,
            canRetry: false,
        });
    });

    it('rejects a missing or oversized token without calling Django', async () => {
        expect(await cancelAccountDeletionAction({ status: 'idle' }, form({ token: 'x'.repeat(65) }))).toEqual({
            status: 'error',
            message: INVALID_LINK_MESSAGE,
            canRetry: false,
        });
        expect(mocks.cancelAccountDeletion).not.toHaveBeenCalled();
    });

    it('says so when Django is unreachable', async () => {
        mocks.cancelAccountDeletion.mockResolvedValue({ ok: false, code: 'unavailable' });

        expect(await cancelAccountDeletionAction({ status: 'idle' }, form({ token: 'abc' }))).toEqual({
            status: 'error',
            message: UNAVAILABLE_MESSAGE,
            canRetry: true,
        });
    });
});

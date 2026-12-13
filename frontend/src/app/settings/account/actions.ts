'use server';

import { revalidatePath } from 'next/cache';

import { isAuthConfigured } from '@/auth';
import { deleteOrganization, requestAccountDeletion } from '@/lib/auth/django';
import { getDjangoAccessToken } from '@/lib/auth/session-token';

import { parseDeletionFailure } from './_lib/parse-errors';
import { DeleteAccountInputSchema, DeleteOrganizationInputSchema, toFieldErrors } from './_lib/schemas';
import { ACCOUNT_DELETION_SCHEDULED_REDIRECT, type DeletionActionState } from './_lib/types';

async function accessTokenOrError(): Promise<string | DeletionActionState> {
    if (!isAuthConfigured()) {
        return parseDeletionFailure({ ok: false, code: 'configuration' });
    }

    return (await getDjangoAccessToken()) ?? parseDeletionFailure({ ok: false, code: 'unauthorized' });
}

/**
 * Schedule deletion of the signed-in account. Django deactivates it and
 * revokes its tokens straight away; the form then ends the local session.
 */
export async function requestAccountDeletionAction(
    _prevState: DeletionActionState,
    formData: FormData,
): Promise<DeletionActionState> {
    const parsed = DeleteAccountInputSchema.safeParse({
        password: formData.get('password'),
        confirm: formData.get('confirm'),
    });

    if (!parsed.success) {
        return { status: 'error', fieldErrors: toFieldErrors(parsed.error), formError: null };
    }

    const accessToken = await accessTokenOrError();

    if (typeof accessToken !== 'string') {
        return accessToken;
    }

    const result = await requestAccountDeletion(accessToken, parsed.data);

    if (!result.ok) {
        return parseDeletionFailure(result);
    }

    // The client signs out (next-auth/react), as the header's Logout does.
    // Clearing the cookie here instead fails both ways: a server redirect renders
    // the next page with the old cookie (the header still shows Logout), and a
    // cookie change without one makes Next refresh this page, which then
    // redirects to /login before the client can navigate.
    return { status: 'scheduled', redirectTo: ACCOUNT_DELETION_SCHEDULED_REDIRECT };
}

/** Permanently delete an organization the user owns, then refresh the page. */
export async function deleteOrganizationAction(
    _prevState: DeletionActionState,
    formData: FormData,
): Promise<DeletionActionState> {
    const parsed = DeleteOrganizationInputSchema.safeParse({
        organizationId: formData.get('organizationId'),
        confirmName: formData.get('confirmName'),
    });

    if (!parsed.success) {
        return { status: 'error', fieldErrors: toFieldErrors(parsed.error), formError: null };
    }

    const accessToken = await accessTokenOrError();

    if (typeof accessToken !== 'string') {
        return accessToken;
    }

    const result = await deleteOrganization(accessToken, parsed.data);

    if (!result.ok) {
        return parseDeletionFailure(result);
    }

    revalidatePath('/settings/account');

    return { status: 'success' };
}

'use server';

import { z } from 'zod';

import { cancelAccountDeletion } from '@/lib/auth/django';

import { type CancelDeletionState, INVALID_LINK_MESSAGE, UNAVAILABLE_MESSAGE } from './_lib/messages';

const tokenSchema = z.string().trim().min(1).max(64);

/** Cancel a scheduled deletion with the emailed token. Public: no session needed. */
export async function cancelAccountDeletionAction(
    _prevState: CancelDeletionState,
    formData: FormData,
): Promise<CancelDeletionState> {
    const token = tokenSchema.safeParse(formData.get('token'));

    if (!token.success) {
        return { status: 'error', message: INVALID_LINK_MESSAGE, canRetry: false };
    }

    const result = await cancelAccountDeletion(token.data);

    if (result.ok) {
        return { status: 'cancelled' };
    }

    // Unknown, used and expired tokens all look the same, on purpose.
    return result.code === 'rejected'
        ? { status: 'error', message: INVALID_LINK_MESSAGE, canRetry: false }
        : { status: 'error', message: UNAVAILABLE_MESSAGE, canRetry: true };
}

'use server';

import { djangoSend } from '@/lib/api/django-client';
import { parseId } from '@/lib/parse-id';

/**
 * Mark a notification and all older ones as read. It does not load the page
 * again: what is marked "Unread" stays so until the next visit.
 */
export async function markReadAction(upToId: number): Promise<{ ok: boolean }> {
    const id = parseId(upToId);

    if (!id) {
        return { ok: false };
    }

    const { ok } = await djangoSend('POST', '/notifications/read/', { up_to_id: id });

    return { ok };
}

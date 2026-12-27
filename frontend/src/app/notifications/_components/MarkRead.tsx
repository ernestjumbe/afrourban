'use client';

import { useEffect } from 'react';

import { NOTIFICATIONS_READ_EVENT } from '@/lib/notifications-read';

import { markReadAction } from '../actions';

/**
 * Marks what the page shows as read once it is on the screen, then tells the
 * bell. The server must not do it while it draws the page, because Next.js may
 * load a page before anyone opens it.
 */
export function MarkRead({ upToId }: { upToId: number }) {
    useEffect(() => {
        markReadAction(upToId).then(
            ({ ok }) => ok && window.dispatchEvent(new Event(NOTIFICATIONS_READ_EVENT)),
            // They stay unread, which is true.
            () => undefined,
        );
    }, [upToId]);

    return null;
}

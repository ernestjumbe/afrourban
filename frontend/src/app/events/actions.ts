'use server';

import { djangoSend } from '@/lib/api/django-client';
import { BookmarkResultSchema, type BookmarkActionResult as Result } from '@/lib/bookmarks';
import { parseId } from '@/lib/parse-id';

/*
 * Bookmarks of the signed-in user. Neither action revalidates a page: on
 * `/account/events` that would take a removed event away at once, and a wrong
 * press could not be undone. `BookmarkToggle` refreshes the pages that need it.
 */

export type BookmarkActionResult = Result;

const GONE = 'This event is not here any more.';

async function changeBookmark(method: 'POST' | 'DELETE', eventId: number): Promise<BookmarkActionResult> {
    // Server actions can be called with anything.
    const id = parseId(eventId);

    if (!id) {
        return { ok: false, message: GONE };
    }

    const result = await djangoSend(method, `/events/${id}/bookmark/`, null, BookmarkResultSchema);

    return result.ok
        ? { ok: true, isBookmarked: result.data.is_bookmarked }
        : { ok: false, message: result.status === 404 ? GONE : result.message };
}

export async function bookmarkAction(eventId: number): Promise<BookmarkActionResult> {
    return changeBookmark('POST', eventId);
}

export async function removeBookmarkAction(eventId: number): Promise<BookmarkActionResult> {
    return changeBookmark('DELETE', eventId);
}

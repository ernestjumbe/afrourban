import { z } from 'zod';

/** What Django answers when the bookmark of an event or a quiz is asked for, added or removed. */
export const BookmarkResultSchema = z.object({ is_bookmarked: z.boolean() });

/** What a bookmark action tells the button. */
export type BookmarkActionResult = { ok: true; isBookmarked: boolean } | { ok: false; message: string };

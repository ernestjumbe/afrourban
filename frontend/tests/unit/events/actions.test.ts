// @vitest-environment node
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { bookmarkAction, removeBookmarkAction } from '@/app/events/actions';
import { djangoSend } from '@/lib/api/django-client';

vi.mock('@/lib/api/django-client', () => ({ djangoSend: vi.fn() }));

const failed = (status: number) => ({ ok: false as const, status, fieldErrors: {}, message: 'The service is unavailable.' });

beforeEach(() => {
    vi.mocked(djangoSend).mockReset();
});

describe('bookmark actions', () => {
    it.each([
        [bookmarkAction, 'POST', true],
        [removeBookmarkAction, 'DELETE', false],
    ] as const)('%o sends %s', async (action, method, isBookmarked) => {
        vi.mocked(djangoSend).mockResolvedValue({ ok: true, status: 200, data: { is_bookmarked: isBookmarked } });

        expect(await action(7)).toEqual({ ok: true, isBookmarked });
        expect(vi.mocked(djangoSend).mock.calls[0]!.slice(0, 3)).toEqual([method, '/events/7/bookmark/', null]);
    });

    it.each([0, -1, 1.5, Number.NaN, '7/../8' as unknown as number, null as unknown as number])('never put %o in an API path', async (id) => {
        expect((await bookmarkAction(id)).ok).toBe(false);
        expect((await removeBookmarkAction(id)).ok).toBe(false);
        expect(djangoSend).not.toHaveBeenCalled();
    });

    it('say in words that an event is gone, and pass other messages on', async () => {
        vi.mocked(djangoSend).mockResolvedValueOnce(failed(404)).mockResolvedValueOnce(failed(503));

        expect(await bookmarkAction(7)).toEqual({ ok: false, message: 'This event is not here any more.' });
        expect(await bookmarkAction(7)).toEqual({ ok: false, message: 'The service is unavailable.' });
    });
});

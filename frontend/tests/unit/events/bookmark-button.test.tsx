import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { BookmarkButton } from '@/app/events/_components/BookmarkButton';
import { bookmarkAction, removeBookmarkAction, type BookmarkActionResult } from '@/app/events/actions';

const refresh = vi.hoisted(() => vi.fn());

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh }) }));
vi.mock('@/app/events/actions', () => ({ bookmarkAction: vi.fn(), removeBookmarkAction: vi.fn() }));

const event = { id: 7, title: 'Afrobeats Night', isBookmarked: false };
const ADD = 'Bookmark Afrobeats Night';
const REMOVE = 'Bookmarked Afrobeats Night. Remove bookmark';

beforeEach(() => {
    refresh.mockReset();
    vi.mocked(bookmarkAction).mockReset().mockResolvedValue({ ok: true, isBookmarked: true });
    vi.mocked(removeBookmarkAction).mockReset().mockResolvedValue({ ok: true, isBookmarked: false });
});

describe('BookmarkButton', () => {
    it('adds and removes a bookmark, says so and keeps the focus', async () => {
        render(<BookmarkButton event={event} />);
        expect(screen.getByRole('button', { name: ADD }).querySelector('svg')).toHaveAttribute('fill', 'none');

        await userEvent.click(screen.getByRole('button', { name: ADD }));

        const button = await screen.findByRole('button', { name: REMOVE });
        expect(bookmarkAction).toHaveBeenCalledWith(7);
        expect(button).toHaveFocus();
        expect(button.querySelector('svg')).toHaveAttribute('fill', 'currentColor');
        expect(screen.getByRole('status')).toHaveTextContent('You bookmarked Afrobeats Night.');

        await userEvent.click(button);

        expect(await screen.findByRole('button', { name: ADD })).toHaveFocus();
        expect(removeBookmarkAction).toHaveBeenCalledWith(7);
        expect(screen.getByRole('status')).toHaveTextContent('You removed the bookmark from Afrobeats Night.');
        expect(refresh).not.toHaveBeenCalled();
    });

    it('sends one request for two quick presses', async () => {
        let finish: (answer: BookmarkActionResult) => void = () => {};
        vi.mocked(bookmarkAction).mockReturnValue(new Promise((resolve) => (finish = resolve)));
        render(<BookmarkButton event={event} />);

        await userEvent.dblClick(screen.getByRole('button'));

        expect(screen.getByRole('button', { name: ADD })).toHaveAttribute('aria-disabled', 'true');
        finish({ ok: true, isBookmarked: true });
        expect(await screen.findByRole('button', { name: REMOVE })).toHaveAttribute('aria-disabled', 'false');
        expect(bookmarkAction).toHaveBeenCalledTimes(1);
        expect(removeBookmarkAction).not.toHaveBeenCalled();
    });

    it('says what went wrong and changes nothing', async () => {
        vi.mocked(bookmarkAction).mockResolvedValue({ ok: false, message: 'Too many requests.' });
        render(<BookmarkButton event={event} refreshes />);

        await userEvent.click(screen.getByRole('button'));

        expect(await screen.findByRole('alert')).toHaveTextContent('Too many requests.');
        expect(screen.getByRole('button', { name: ADD })).toBeInTheDocument();
        expect(refresh).not.toHaveBeenCalled();
    });

    it('loads the page again after success when asked to', async () => {
        render(<BookmarkButton event={event} refreshes />);

        await userEvent.click(screen.getByRole('button'));

        await screen.findByRole('button', { name: REMOVE });
        expect(refresh).toHaveBeenCalledTimes(1);
    });

    it('takes over the value of a page that was loaded again', () => {
        const { rerender } = render(<BookmarkButton event={event} />);

        rerender(<BookmarkButton event={{ ...event, isBookmarked: true }} />);

        expect(screen.getByRole('button', { name: REMOVE })).toBeInTheDocument();
    });
});

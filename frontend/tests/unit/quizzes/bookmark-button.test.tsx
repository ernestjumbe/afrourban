import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { QuizBookmarkButton } from '@/app/quizzes/_components/QuizBookmarkButton';
import { bookmarkQuizAction, removeQuizBookmarkAction } from '@/app/quizzes/actions';

/* What both bookmark buttons share is tested in `events/bookmark-button.test.tsx`. */

const refresh = vi.hoisted(() => vi.fn());

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh }) }));
vi.mock('@/app/quizzes/actions', () => ({ bookmarkQuizAction: vi.fn(), removeQuizBookmarkAction: vi.fn() }));

const quiz = { id: 4, title: 'Highlife legends', isBookmarked: false };
const ADD = 'Bookmark Highlife legends';
const BOOKMARKED = 'Bookmarked Highlife legends. Remove bookmark';

beforeEach(() => {
    refresh.mockReset();
    vi.mocked(bookmarkQuizAction).mockReset().mockResolvedValue({ ok: true, isBookmarked: true });
    vi.mocked(removeQuizBookmarkAction).mockReset().mockResolvedValue({ ok: true, isBookmarked: false });
});

describe('QuizBookmarkButton', () => {
    it('adds and removes the bookmark of its quiz', async () => {
        render(<QuizBookmarkButton quiz={quiz} />);

        await userEvent.click(screen.getByRole('button', { name: ADD }));
        expect(await screen.findByRole('button', { name: BOOKMARKED })).toHaveFocus();
        expect(bookmarkQuizAction).toHaveBeenCalledWith(4);
        expect(screen.getByRole('status')).toHaveTextContent('You bookmarked Highlife legends.');

        await userEvent.click(screen.getByRole('button', { name: BOOKMARKED }));
        expect(await screen.findByRole('button', { name: ADD })).toHaveFocus();
        expect(removeQuizBookmarkAction).toHaveBeenCalledWith(4);
        expect(refresh).not.toHaveBeenCalled();
    });

    it('says what it does in a list, and can be undone', async () => {
        render(<QuizBookmarkButton quiz={{ ...quiz, isBookmarked: true }} inList />);

        await userEvent.click(screen.getByRole('button', { name: 'Remove Highlife legends from your saved quizzes' }));
        const undo = await screen.findByRole('button', { name: 'Undo removing Highlife legends' });
        expect(screen.getByText('Removed')).toBeInTheDocument();

        await userEvent.click(undo);
        expect(await screen.findByRole('button', { name: /^Remove/ })).toBeInTheDocument();
        expect(screen.queryByText('Removed')).not.toBeInTheDocument();
    });

    it('says what went wrong and keeps its state', async () => {
        vi.mocked(bookmarkQuizAction).mockResolvedValue({ ok: false, message: 'This quiz is not here any more.' });
        render(<QuizBookmarkButton quiz={quiz} refreshes />);

        await userEvent.click(screen.getByRole('button'));

        expect(await screen.findByRole('alert')).toHaveTextContent('This quiz is not here any more.');
        expect(screen.getByRole('button', { name: ADD })).toBeInTheDocument();
        expect(refresh).not.toHaveBeenCalled();
    });

    it('loads the page again after success when asked to', async () => {
        render(<QuizBookmarkButton quiz={quiz} refreshes />);

        await userEvent.click(screen.getByRole('button'));

        await screen.findByRole('button', { name: BOOKMARKED });
        expect(refresh).toHaveBeenCalledTimes(1);
    });
});

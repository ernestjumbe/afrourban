import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import AccountQuizzesPage from '@/app/account/quizzes/page';
import type { Quiz } from '@/app/quizzes/_lib/schemas';
import { removeQuizBookmarkAction } from '@/app/quizzes/actions';
import { djangoGet } from '@/lib/api/django-client';

import { failed, listOf, ok } from '../members/fixtures';

const refresh = vi.hoisted(() => vi.fn());

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh }) }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn() }));
vi.mock('@/app/quizzes/actions', () => ({ bookmarkQuizAction: vi.fn(), removeQuizBookmarkAction: vi.fn() }));

const quiz = (id: number, title: string, changes: Partial<Quiz> = {}): Quiz => ({
    id,
    title,
    difficulty: 'easy',
    question_count: 5,
    tags: [{ id: 2, name: 'Music', kind: 'topic', colour: 'music' }],
    ...changes,
});

const open = async (query = {}) => render(await AccountQuizzesPage({ searchParams: Promise.resolve(query) }));

beforeEach(() => {
    refresh.mockReset();
    vi.mocked(djangoGet).mockReset();
});

describe('/account/quizzes', () => {
    it('lists the saved quizzes, and asks for nothing else', async () => {
        vi.mocked(djangoGet).mockResolvedValue(
            ok(listOf([quiz(1, 'Highlife legends', { best_correct_count: 3, best_total_questions: 5 }), quiz(2, 'Capitals')])),
        );
        await open();

        const section = within(screen.getByRole('region', { name: 'Saved quizzes' }));
        expect(section.getAllByRole('link').map((link) => link.getAttribute('href'))).toEqual(['/quizzes/1', '/quizzes/2']);
        expect(section.getByText('Music quiz, easy, 5 questions. Your best: 3 of 5')).toBeInTheDocument();
        expect(screen.getByText(/Only you see them\./)).toBeInTheDocument();
        expect(screen.queryByRole('navigation')).not.toBeInTheDocument();
        // Staff cannot use the members API.
        expect(vi.mocked(djangoGet).mock.calls.map(([path]) => path)).toEqual(['/quizzes/bookmarks/?page=1']);
    });

    it('keeps a row after its bookmark is removed, so that it can be undone', async () => {
        vi.mocked(removeQuizBookmarkAction).mockResolvedValue({ ok: true, isBookmarked: false });
        vi.mocked(djangoGet).mockResolvedValue(ok(listOf([quiz(1, 'Highlife legends')])));
        await open();

        await userEvent.click(screen.getByRole('button', { name: 'Remove Highlife legends from your saved quizzes' }));

        expect(await screen.findByRole('button', { name: 'Undo removing Highlife legends' })).toHaveFocus();
        expect(screen.getByText('Removed')).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Highlife legends' })).toBeInTheDocument();
        expect(refresh).not.toHaveBeenCalled();
    });

    it('says when there are none', async () => {
        vi.mocked(djangoGet).mockResolvedValue(ok(listOf([])));
        await open();

        expect(screen.getByText(/You have no saved quizzes yet\./)).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Find a quiz' })).toHaveAttribute('href', '/quizzes');
        expect(screen.queryByRole('region')).not.toBeInTheDocument();
    });

    it('has pages', async () => {
        vi.mocked(djangoGet).mockResolvedValue(ok({ ...listOf([quiz(1, 'Highlife legends')], 41), next: 'x', previous: 'x' }));
        await open({ page: '2' });

        expect(vi.mocked(djangoGet).mock.calls[0]![0]).toBe('/quizzes/bookmarks/?page=2');
        expect(screen.getByRole('link', { name: 'Previous' })).toHaveAttribute('href', '/account/quizzes');
        expect(screen.getByRole('link', { name: 'Next' })).toHaveAttribute('href', '/account/quizzes?page=3');
    });

    it('leads back from a page after the last one', async () => {
        vi.mocked(djangoGet).mockResolvedValue(ok({ ...listOf([], 20), previous: 'x' }));
        await open({ page: '9' });

        expect(screen.getByText(/There are no quizzes on this page of the list\./)).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Back to the first page' })).toHaveAttribute('href', '/account/quizzes');
        // It would lead to another empty page.
        expect(screen.queryByRole('link', { name: 'Previous' })).not.toBeInTheDocument();
    });

    it('says when the list cannot be loaded', async () => {
        vi.mocked(djangoGet).mockResolvedValue(failed(503, undefined, 'The service is unavailable.'));
        await open();

        expect(screen.getByRole('alert')).toHaveTextContent('The service is unavailable.');
        expect(screen.queryByText(/no saved quizzes/)).not.toBeInTheDocument();
    });
});

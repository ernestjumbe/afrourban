import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import HomePage from '@/app/page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet, djangoPublicGet } from '@/lib/api/django-client';

vi.mock('@/lib/api/access-token', () => ({ readAccessToken: vi.fn() }));
vi.mock('@/app/quizzes/actions', () => ({ checkDailyAnswerAction: vi.fn() }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn(), djangoPublicGet: vi.fn() }));

const props = { searchParams: Promise.resolve({}) };

const quiz = { id: 3, title: 'Whose jollof is it?', difficulty: 'easy', question_count: 5, tags: [{ id: 1, name: 'Food' }] };
const event = {
    id: 9,
    organization_id: 1,
    organization_name: 'Test host',
    title: 'Test supper',
    description: '',
    category: 'food_drink',
    // Already the next day in Lagos.
    start_at: '2027-01-13T23:30:00Z',
    end_at: '2027-01-14T02:00:00Z',
    timezone: 'Africa/Lagos',
    location: { type: 'physical', web_url: null, country: 'Denmark', state: null, city: 'Copenhagen', postcode: null, venue: null, street: null },
    cover_image_url: null,
    tickets_url: null,
    is_bookmarked: false,
    is_mine: false,
};

const daily = {
    question: { id: 20, text: 'Who makes adire?', choices: [{ id: 77, text: 'Zulu', image_url: null }, { id: 78, text: 'Yoruba', image_url: null }] },
    quiz,
};

function list(results: unknown[]) {
    return { ok: true as const, status: 200, data: { count: results.length, next: null, previous: null, results } };
}

describe('HomePage', () => {
    beforeEach(() => void vi.clearAllMocks());

    it('gives signed-out visitors a question to play and asks them to log in once', async () => {
        vi.mocked(readAccessToken).mockResolvedValue(null);
        vi.mocked(djangoPublicGet).mockResolvedValue({ ok: true, status: 200, data: daily });

        render(await HomePage(props));

        expect(screen.getByRole('heading', { name: 'Who makes adire?' })).toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Yoruba' })).toBeInTheDocument();
        expect(screen.getAllByText(/log in/i)).toHaveLength(1);
        expect(screen.getByRole('link', { name: 'Log in' })).toHaveAttribute('href', '/login');
        expect(screen.getByRole('link', { name: 'Create an account to play' })).toHaveAttribute('href', '/registration?question=20');
        expect(screen.queryByRole('list', { name: 'Topics' })).not.toBeInTheDocument();
        expect(djangoGet).not.toHaveBeenCalled();
    });

    it('shows signed-out visitors the topics when there is no question', async () => {
        vi.mocked(readAccessToken).mockResolvedValue(null);
        vi.mocked(djangoPublicGet).mockResolvedValue({ ok: false, status: 503, fieldErrors: {}, message: 'Unavailable' });

        render(await HomePage(props));

        expect(screen.getByRole('list', { name: 'Topics' })).toBeInTheDocument();
    });

    it('does not ask signed-in visitors to log in or sign up', async () => {
        vi.mocked(readAccessToken).mockResolvedValue('token');
        vi.mocked(djangoGet).mockImplementation(async (path) => list(path === '/quizzes/' ? [quiz] : [event]));

        render(await HomePage(props));

        expect(screen.queryByText(/log in/i)).not.toBeInTheDocument();
        expect(djangoPublicGet).not.toHaveBeenCalled();
        expect(screen.queryByRole('link', { name: /create an account/i })).not.toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Play a quiz' })).toHaveAttribute('href', '/quizzes');
        expect(screen.getByRole('link', { name: 'Whose jollof is it?' })).toHaveAttribute('href', '/quizzes/3');
        expect(screen.getByRole('link', { name: 'Test supper' })).toHaveAttribute('href', '/events/9');
        expect(screen.getByText(/^Thu,? 14 Jan$/)).toBeInTheDocument();
        expect(screen.getByText('Copenhagen, Denmark')).toBeInTheDocument();
    });

    it.each([
        ['nothing is published', async () => list([])],
        [
            'the session is rejected',
            async () => {
                throw new Error('NEXT_REDIRECT /login');
            },
        ],
    ])('falls back to the topics when %s', async (_reason, load) => {
        vi.mocked(readAccessToken).mockResolvedValue('token');
        vi.mocked(djangoGet).mockImplementation(load);

        render(await HomePage(props));

        expect(screen.getByRole('list', { name: 'Topics' })).toBeInTheDocument();
        expect(screen.queryByRole('heading', { name: 'Then go out and meet people' })).not.toBeInTheDocument();
        expect(screen.queryByText(/log in/i)).not.toBeInTheDocument();
    });
});

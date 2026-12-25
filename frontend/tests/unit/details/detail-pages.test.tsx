import { render, screen, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import BusinessPage from '@/app/businesses/[businessId]/page';
import EventPage from '@/app/events/[eventId]/page';
import QuizPage from '@/app/quizzes/[quizId]/page';
import AttemptPage from '@/app/quizzes/attempts/[attemptId]/page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';

vi.mock('@/lib/api/access-token', () => ({ readAccessToken: vi.fn() }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn(), djangoSend: vi.fn() }));
vi.mock('next/navigation', () => ({
    notFound: () => {
        throw new Error('not found');
    },
    redirect: vi.fn(),
    useRouter: () => ({ refresh: vi.fn() }),
}));

const quiz = { id: 1, title: 'Capitals', difficulty: 'easy', question_count: 2, tags: [{ id: 2, name: 'Geography' }] };
const attempt = {
    id: 5,
    quiz: { id: 1, title: 'Capitals' },
    status: 'completed',
    total_questions: 2,
    resolved_count: 2,
    started_at: '2026-12-01T10:00:00Z',
    correct_count: 1,
    questions: null as unknown,
};
const event = {
    id: 1,
    organization_id: 7,
    organization_name: 'Griot Book Club',
    title: 'Book night',
    description: 'We read together.',
    category: 'arts_culture',
    start_at: '2099-01-01T19:00:00Z',
    end_at: '2099-01-01T20:00:00Z',
    location: { type: 'physical', web_url: null, country: 'Denmark', state: null, city: 'Copenhagen', postcode: '2300' },
    cover_image_url: null,
    tickets_url: 'https://example.com/tickets',
};
const business = {
    id: 7,
    owner_id: 1,
    name: 'Griot Book Club',
    description: 'Readers.',
    organization_type: 'online_community',
    is_online_only: true,
    physical_address: null,
    logo_url: null,
    cover_image_url: null,
    created_at: '',
    updated_at: '',
};

const list = (results: unknown[]) => ({ count: results.length, next: null, previous: null, results });

/** Answer each path with its data. Anything else is a 404. */
function api(answers: Record<string, unknown>) {
    vi.mocked(djangoGet).mockImplementation(async (path: string) =>
        path in answers
            ? { ok: true, status: 200, data: answers[path] as never }
            : { ok: false, status: 404, fieldErrors: {}, message: 'Not found.' },
    );
}

const pages = [
    { path: '/quizzes/1', open: (id: string) => QuizPage({ params: Promise.resolve({ quizId: id }) }) },
    { path: '/quizzes/attempts/1', open: (id: string) => AttemptPage({ params: Promise.resolve({ attemptId: id }) }) },
    { path: '/events/1', open: (id: string) => EventPage({ params: Promise.resolve({ eventId: id }) }) },
    { path: '/businesses/1', open: (id: string) => BusinessPage({ params: Promise.resolve({ businessId: id }) }) },
];

beforeEach(() => {
    vi.mocked(djangoGet).mockReset();
    vi.mocked(readAccessToken).mockResolvedValue('token');
});

describe.each(pages)('$path', ({ path, open }) => {
    it('asks signed-out visitors to log in and come back', async () => {
        vi.mocked(readAccessToken).mockResolvedValue(null);

        render(await open('1'));

        expect(screen.getByRole('link', { name: 'Log in' })).toHaveAttribute('href', `/login?callbackUrl=${encodeURIComponent(path)}`);
        expect(djangoGet).not.toHaveBeenCalled();
    });

    it('is not found for a bad or unknown id', async () => {
        api({});

        await expect(open('abc')).rejects.toThrow('not found');
        await expect(open('1')).rejects.toThrow('not found');
    });
});

describe('quiz', () => {
    const started = '/quizzes/attempts/?quiz_id=1&status=in_progress&page_size=1';
    const completed = '/quizzes/attempts/?quiz_id=1&status=completed&page_size=5';

    it('offers to start', async () => {
        api({ '/quizzes/1/': quiz, [started]: list([]), [completed]: list([]) });

        render(await pages[0]!.open('1'));

        expect(screen.getByText('Geography quiz, easy, 2 questions')).toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Start the quiz' })).toBeInTheDocument();
        expect(screen.queryByRole('heading', { name: 'Your results' })).not.toBeInTheDocument();
    });

    it('offers to carry on, and lists earlier results', async () => {
        api({
            '/quizzes/1/': quiz,
            [started]: list([{ ...attempt, id: 6, status: 'in_progress', resolved_count: 1, correct_count: null }]),
            [completed]: list([attempt]),
        });

        render(await pages[0]!.open('1'));

        expect(screen.getByRole('link', { name: 'Carry on' })).toHaveAttribute('href', '/quizzes/attempts/6');
        expect(screen.getByRole('button', { name: 'Start again' })).toBeInTheDocument();
        expect(screen.getByRole('link', { name: '1 of 2 right' })).toHaveAttribute('href', '/quizzes/attempts/5');
    });

    it('shows the finished cloth and the right answers', async () => {
        const choices = [
            { id: 1, text: 'Accra', image_url: null },
            { id: 2, text: 'Kumasi', image_url: null },
        ];
        const question = { position: 1, text: 'Capital of Ghana?', outcome: 'correct', selected_choice_id: 1, correct_choice_id: 1, choices };
        api({
            '/quizzes/attempts/5/': {
                ...attempt,
                questions: [question, { ...question, position: 2, text: 'And again?', outcome: 'incorrect', selected_choice_id: 2 }],
            },
            '/quizzes/1/': quiz,
        });

        const { container } = render(await pages[1]!.open('5'));

        expect(screen.getByRole('heading', { level: 1, name: '1 of 2. This cloth is yours.' })).toBeInTheDocument();
        expect([...container.querySelectorAll('[data-strip]')].map((strip) => strip.getAttribute('data-strip'))).toEqual(['right', 'missed']);
        expect(screen.getByText('Your answer, right')).toBeInTheDocument();
        expect(screen.getByText('Right answer')).toBeInTheDocument();
        expect(screen.getByText('Your answer')).toBeInTheDocument();
    });

    it('explains a round that was started again', async () => {
        api({ '/quizzes/attempts/5/': { ...attempt, status: 'abandoned', correct_count: null } });

        render(await pages[1]!.open('5'));

        expect(screen.getByRole('link', { name: 'Back to the quiz' })).toHaveAttribute('href', '/quizzes/1');
    });
});

describe('event', () => {
    const past = '/events/?organization_id=7&when=past&page_size=4';

    it('shows the event, its host and what they hosted before', async () => {
        api({ '/events/1/': event, [past]: list([{ ...event, id: 2, title: 'Last book night' }]) });

        render(await pages[2]!.open('1'));

        expect(screen.getByRole('link', { name: 'Get tickets' })).toHaveAttribute('href', 'https://example.com/tickets');
        expect(screen.getByText('Copenhagen, 2300, Denmark')).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'See more from this host' })).toHaveAttribute('href', '/businesses/7');
        expect(screen.getByRole('link', { name: 'Last book night' })).toHaveAttribute('href', '/events/2');
    });

    it('has no tickets once it has ended, and no host when a person runs it', async () => {
        api({
            '/events/1/': { ...event, organization_id: null, organization_name: null, start_at: '2020-01-01T19:00:00Z', end_at: '2020-01-01T20:00:00Z' },
        });

        render(await pages[2]!.open('1'));

        expect(screen.getByText('This event has ended.')).toBeInTheDocument();
        expect(screen.queryByRole('link', { name: 'Get tickets' })).not.toBeInTheDocument();
        expect(screen.queryByText('Hosted by')).not.toBeInTheDocument();
    });
});

it('shows a business with its upcoming and past events', async () => {
    api({
        '/organizations/7/': business,
        '/events/?organization_id=7&page_size=20': list([event]),
        '/events/?organization_id=7&page_size=20&when=past': list([{ ...event, id: 2, title: 'Last book night' }]),
    });

    render(await pages[3]!.open('7'));

    expect(screen.getByRole('heading', { level: 1, name: 'Griot Book Club' })).toBeInTheDocument();
    expect(screen.getByText('Online only')).toBeInTheDocument();
    const [upcoming, hosted] = screen.getAllByRole('list');
    expect(within(upcoming!).getByRole('link', { name: 'Book night' })).toHaveAttribute('href', '/events/1');
    expect(within(hosted!).getByRole('link', { name: 'Last book night' })).toHaveAttribute('href', '/events/2');
});

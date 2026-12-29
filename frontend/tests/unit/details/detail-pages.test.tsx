import { render, screen, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import BusinessPage from '@/app/brand-spaces/[businessId]/page';
import EventPage from '@/app/events/[eventId]/page';
import QuizPage from '@/app/quizzes/[quizId]/page';
import AttemptPage from '@/app/quizzes/attempts/[attemptId]/page';
import { auth } from '@/auth';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet, djangoPublicGet } from '@/lib/api/django-client';

vi.mock('@/auth', () => ({ auth: vi.fn() }));
vi.mock('@/lib/api/access-token', () => ({ readAccessToken: vi.fn() }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn(), djangoPublicGet: vi.fn(), djangoSend: vi.fn() }));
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
    timezone: 'Europe/Copenhagen',
    location: { type: 'physical', web_url: null, country: 'Denmark', state: null, city: 'Copenhagen', postcode: '2300', venue: 'Pumpehuset', street: 'Main Street 1' },
    cover_image_url: null,
    tickets_url: 'https://example.com/tickets',
    is_bookmarked: false,
    is_mine: false,
};
const business = {
    id: 7,
    owner_id: 1,
    name: 'Griot Book Club',
    description: 'Readers.',
    organization_type: 'online_community',
    is_online_only: true,
    physical_address: null,
    website_url: null,
    contact_email: null,
    contact_phone: null,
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
    { path: '/brand-spaces/1', open: (id: string) => BusinessPage({ params: Promise.resolve({ businessId: id }) }) },
];

beforeEach(() => {
    vi.mocked(djangoGet).mockReset();
    vi.mocked(djangoPublicGet).mockResolvedValue({ ok: false, status: 503, fieldErrors: {}, message: 'The service is unavailable.' });
    vi.mocked(readAccessToken).mockResolvedValue('token');
    vi.mocked(auth).mockResolvedValue({ user: { id: '2' } } as never);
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

    it('says which quiz it is to signed-out visitors', async () => {
        vi.mocked(readAccessToken).mockResolvedValue(null);
        vi.mocked(djangoPublicGet).mockResolvedValue({ ok: true, status: 200, data: quiz });

        render(await pages[0]!.open('1'));

        expect(djangoPublicGet).toHaveBeenCalledWith('/quizzes/1/', expect.anything());
        expect(screen.getByRole('heading', { level: 1, name: 'Capitals' })).toBeInTheDocument();
        expect(screen.getByText('Geography quiz, easy, 2 questions')).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Log in to play' })).toHaveAttribute('href', '/login?callbackUrl=%2Fquizzes%2F1');
        expect(screen.getByRole('link', { name: 'Create an account' })).toHaveAttribute('href', '/registration');
    });

    const tagged = {
        ...quiz,
        tags: [
            { id: 1, name: '1500 to 1800', slug: '1500-to-1800', kind: 'period', colour: '', position: 20 },
            { id: 4, name: 'Before 1500', slug: 'before-1500', kind: 'period', colour: '', position: 10 },
            { id: 2, name: 'Football', slug: 'football', kind: 'other', colour: '' },
            { id: 3, name: 'Music', slug: 'music', kind: 'topic', colour: 'music' },
        ],
        countries: [{ code: 'GH', name: 'Ghana' }],
        regions: [{ code: 'caribbean', name: 'Caribbean' }],
    };
    const links = () =>
        within(screen.getByRole('navigation', { name: 'More like this' }))
            .getAllByRole('link')
            .map((link) => [link.textContent, link.getAttribute('href')]);

    it.each(['signed in', 'signed out'])('links to quizzes about the same things: %s', async (visitor) => {
        if (visitor === 'signed out') {
            vi.mocked(readAccessToken).mockResolvedValue(null);
            vi.mocked(djangoPublicGet).mockResolvedValue({ ok: true, status: 200, data: tagged });
        } else {
            api({ '/quizzes/1/': tagged, [started]: list([]), [completed]: list([]) });
        }

        render(await QuizPage({ params: Promise.resolve({ quizId: '1' }) }));

        expect(links()).toEqual([
            ['Music', '/quizzes?topic=music'],
            ['Ghana', '/quizzes?place=GH'],
            ['Caribbean', '/quizzes?place=caribbean'],
            ['Before 1500', '/quizzes?period=before-1500'],
            ['1500 to 1800', '/quizzes?period=1500-to-1800'],
            ['Football', '/quizzes?tag=football'],
        ]);
    });

    it('links to General, and shows no links from an older backend', async () => {
        const general = { ...quiz, tags: [{ id: 1, name: 'General', slug: 'general', kind: 'topic', colour: '' }], countries: [], regions: [] };
        api({ '/quizzes/1/': general, [started]: list([]), [completed]: list([]) });
        const { unmount } = render(await QuizPage({ params: Promise.resolve({ quizId: '1' }) }));
        expect(links()).toEqual([['General', '/quizzes?topic=general']]);
        unmount();

        api({ '/quizzes/1/': quiz, [started]: list([]), [completed]: list([]) });
        render(await QuizPage({ params: Promise.resolve({ quizId: '1' }) }));
        expect(screen.queryByRole('navigation', { name: 'More like this' })).not.toBeInTheDocument();
    });

    it('is not found for signed-out visitors when there is no such quiz', async () => {
        vi.mocked(readAccessToken).mockResolvedValue(null);
        vi.mocked(djangoPublicGet).mockResolvedValue({ ok: false, status: 404, fieldErrors: {}, message: 'Not found.' });

        await expect(pages[0]!.open('1')).rejects.toThrow('not found');
    });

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
        // "Start again" only opens the question; the button inside does it.
        expect(screen.getByText('Start again').tagName).toBe('SUMMARY');
        expect(screen.getByText('Start again').closest('details')).not.toHaveAttribute('open');
        expect(screen.getByRole('button', { name: 'Yes, start again', hidden: true })).toBeInTheDocument();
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

    describe('bookmark', () => {
        const BOOKMARK = '/quizzes/1/bookmark/';
        const RESULT = '/quizzes/attempts/5/';
        const ready = { '/quizzes/1/': quiz, [started]: list([]), [completed]: list([]) };
        const button = () => screen.queryByRole('button', { name: /^Bookmark/ });
        const asked = () => vi.mocked(djangoGet).mock.calls.map(([path]) => path);

        it.each([
            [false, 'Bookmark Capitals'],
            [true, 'Bookmarked Capitals. Remove bookmark'],
        ])('is the last button on the quiz page (%s)', async (is_bookmarked, name) => {
            api({ ...ready, [BOOKMARK]: { is_bookmarked } });
            const { container } = render(await pages[0]!.open('1'));

            const buttons = within(container.querySelector<HTMLElement>('.quiz-ways')!).getAllByRole('button');
            expect(buttons).toHaveLength(3);
            expect(buttons.at(-1)).toHaveAccessibleName(name);
        });

        it('is left out when its state is not known, and the page still works', async () => {
            api(ready);
            const { unmount } = render(await pages[0]!.open('1'));
            expect(screen.getByRole('button', { name: 'Start the quiz' })).toBeInTheDocument();
            expect(button()).not.toBeInTheDocument();
            unmount();

            api({ [RESULT]: attempt, '/quizzes/1/': quiz });
            render(await pages[1]!.open('5'));
            expect(screen.getByRole('button', { name: 'Play again' })).toBeInTheDocument();
            expect(button()).not.toBeInTheDocument();
        });

        it('is not there for signed-out visitors', async () => {
            vi.mocked(readAccessToken).mockResolvedValue(null);
            vi.mocked(djangoPublicGet).mockResolvedValue({ ok: true, status: 200, data: quiz });
            render(await pages[0]!.open('1'));

            expect(button()).not.toBeInTheDocument();
            expect(djangoGet).not.toHaveBeenCalled();
        });

        it('comes after the other ways on from a result', async () => {
            api({ [RESULT]: attempt, '/quizzes/1/': quiz, [BOOKMARK]: { is_bookmarked: true } });
            const { container } = render(await pages[1]!.open('5'));

            const actions = [...container.querySelectorAll('.empty-page__actions :is(a, button)')];
            expect(actions).toHaveLength(3);
            expect(actions.at(-1)).toHaveAccessibleName('Bookmarked Capitals. Remove bookmark');
        });

        it('is not there on the result of an unpublished quiz', async () => {
            api({ [RESULT]: attempt, [BOOKMARK]: { is_bookmarked: true } });
            render(await pages[1]!.open('5'));

            expect(button()).not.toBeInTheDocument();
            expect(asked()).not.toContain(BOOKMARK);
        });

        it.each(['in_progress', 'abandoned'])('is not there while a round is %s', async (status) => {
            api({ [RESULT]: { ...attempt, status, correct_count: null }, '/quizzes/1/': quiz, [BOOKMARK]: { is_bookmarked: true } });
            render(await pages[1]!.open('5'));

            expect(button()).not.toBeInTheDocument();
            expect(asked()).not.toContain(BOOKMARK);
        });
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
        expect(screen.getByRole('button', { name: 'Bookmark Book night' })).toBeInTheDocument();
        expect(screen.getByText('Thursday 1 January 2099, 20:00 to 21:00 local time')).toBeInTheDocument();
        expect(screen.getByText('Pumpehuset, Copenhagen, Denmark')).toBeInTheDocument();
        expect(screen.getByText('Main Street 1')).toBeInTheDocument();
        expect(screen.getByText('Copenhagen 2300, Denmark')).toBeInTheDocument();
        expect(screen.queryByText(/not given a street address/)).not.toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Open in Google Maps' })).toHaveAttribute(
            'href',
            'https://www.google.com/maps/search/?api=1&query=Pumpehuset%2C+Main+Street+1%2C+Copenhagen+2300%2C+Denmark',
        );
        expect(screen.getByRole('link', { name: 'See more from this host' })).toHaveAttribute('href', '/brand-spaces/7');
        expect(screen.getByRole('link', { name: 'Last book night' })).toHaveAttribute('href', '/events/2');
    });

    it('has an edit link for its host only', async () => {
        api({ '/events/1/': event, [past]: list([]) });
        const { unmount } = render(await pages[2]!.open('1'));
        expect(screen.queryByRole('link', { name: 'Edit event' })).not.toBeInTheDocument();
        unmount();

        api({ '/events/1/': { ...event, is_mine: true }, [past]: list([]) });
        render(await pages[2]!.open('1'));
        expect(screen.getByRole('link', { name: 'Edit event' })).toHaveAttribute('href', '/account/hosting/1/edit');
    });

    it('says so when there is no street address, and has no map for an online event', async () => {
        const place = { ...event.location, venue: null, street: null };
        api({ '/events/1/': { ...event, location: place }, [past]: list([]) });
        const { unmount } = render(await pages[2]!.open('1'));
        expect(screen.getByText('The host has not given a street address.')).toBeInTheDocument();
        unmount();

        api({
            '/events/1/': { ...event, location: { ...place, type: 'web', web_url: 'https://example.com/live', country: null, city: null, postcode: null } },
            [past]: list([]),
        });
        render(await pages[2]!.open('1'));
        expect(screen.getByRole('link', { name: 'Join online' })).toBeInTheDocument();
        expect(screen.queryByRole('link', { name: 'Open in Google Maps' })).not.toBeInTheDocument();
    });

    it('says which event it is to signed-out visitors', async () => {
        const { id, title, category, start_at, end_at, timezone } = event;
        vi.mocked(readAccessToken).mockResolvedValue(null);
        vi.mocked(djangoPublicGet).mockResolvedValue({
            ok: true,
            status: 200,
            data: { id, title, category, start_at, end_at, timezone, location_type: 'physical', country: 'Denmark', city: 'Copenhagen' },
        });

        render(await pages[2]!.open('1'));

        expect(djangoPublicGet).toHaveBeenCalledWith('/events/1/summary/', expect.anything());
        expect(djangoGet).not.toHaveBeenCalled();
        expect(screen.getByRole('heading', { level: 1, name: 'Book night' })).toBeInTheDocument();
        expect(screen.getByText('Copenhagen, Denmark')).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Log in to see more' })).toHaveAttribute('href', '/login?callbackUrl=%2Fevents%2F1');
        expect(screen.queryByRole('button', { name: /^Bookmark/ })).not.toBeInTheDocument();
    });

    it('is not found for signed-out visitors when there is no such event', async () => {
        vi.mocked(readAccessToken).mockResolvedValue(null);
        vi.mocked(djangoPublicGet).mockResolvedValue({ ok: false, status: 404, fieldErrors: {}, message: 'Not found.' });

        await expect(pages[2]!.open('1')).rejects.toThrow('not found');
    });

    it('has no tickets once it has ended, and no host when a person runs it', async () => {
        api({
            '/events/1/': { ...event, organization_id: null, organization_name: null, start_at: '2020-01-01T19:00:00Z', end_at: '2020-01-01T20:00:00Z', is_bookmarked: true },
        });

        render(await pages[2]!.open('1'));

        expect(screen.getByText('This event has ended.')).toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Bookmarked Book night. Remove bookmark' })).toBeInTheDocument();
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

describe('a business', () => {
    const noEvents = { '/events/?organization_id=7&page_size=20': list([]), '/events/?organization_id=7&page_size=20&when=past': list([]) };

    it('says how to find and contact it', async () => {
        api({
            ...noEvents,
            '/organizations/7/': {
                ...business,
                is_online_only: false,
                physical_address: '1 High Street\r\nLeeds',
                website_url: 'https://example.com/griot',
                contact_email: 'hello@example.com',
                contact_phone: '+44 (0)20 7946 0000',
            },
        });

        render(await pages[3]!.open('7'));

        expect(screen.getByRole('link', { name: 'Visit website' })).toHaveAttribute('href', 'https://example.com/griot');
        expect(screen.getByRole('link', { name: 'hello@example.com' })).toHaveAttribute('href', 'mailto:hello@example.com');
        expect(screen.getByRole('link', { name: '+44 (0)20 7946 0000' })).toHaveAttribute('href', 'tel:+442079460000');
        expect(screen.getByRole('link', { name: 'Open in Google Maps' })).toHaveAttribute(
            'href',
            'https://www.google.com/maps/search/?api=1&query=1+High+Street%2C+Leeds',
        );
        expect(screen.queryByRole('link', { name: 'Edit this Brand Space' })).not.toBeInTheDocument();
    });

    it('has an edit link for its owner, and nothing for details it lacks', async () => {
        vi.mocked(auth).mockResolvedValue({ user: { id: '1' } } as never);
        api({ ...noEvents, '/organizations/7/': business });

        render(await pages[3]!.open('7'));

        expect(screen.getByRole('link', { name: 'Edit this Brand Space' })).toHaveAttribute('href', '/account/brand-spaces/7/edit');
        expect(screen.queryByRole('link', { name: 'Visit website' })).not.toBeInTheDocument();
        expect(screen.queryByText('Contact')).not.toBeInTheDocument();
    });

    it('shows signed-out visitors which business it is', async () => {
        vi.mocked(readAccessToken).mockResolvedValue(null);
        const { id, name, description, organization_type } = business;
        vi.mocked(djangoPublicGet).mockResolvedValue({ ok: true, status: 200, data: { id, name, description, organization_type } });

        render(await pages[3]!.open('7'));

        expect(djangoPublicGet).toHaveBeenCalledWith('/organizations/7/summary/', expect.anything());
        expect(djangoGet).not.toHaveBeenCalled();
        expect(screen.getByRole('heading', { level: 1, name: 'Griot Book Club' })).toBeInTheDocument();
        expect(screen.getByText('Readers.')).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Log in to see more' })).toHaveAttribute('href', '/login?callbackUrl=%2Fbrand-spaces%2F7');
    });

    it('is not found for signed-out visitors when there is no such business', async () => {
        vi.mocked(readAccessToken).mockResolvedValue(null);
        vi.mocked(djangoPublicGet).mockResolvedValue({ ok: false, status: 404, fieldErrors: {}, message: 'Not found.' });

        await expect(pages[3]!.open('7')).rejects.toThrow('not found');
    });
});

describe('town of a business', () => {
    const physical = { ...business, is_online_only: false, physical_address: '1 High Street', place: null as unknown };
    const prompt = /Choose your town from the list so people can find you in search/;

    async function open(data: unknown, userId: string) {
        vi.mocked(readAccessToken).mockResolvedValue('token');
        vi.mocked(auth).mockResolvedValue({ user: { id: userId } } as never);
        const events = '/events/?organization_id=7&page_size=20';
        api({ '/organizations/7/': data, [events]: list([]), [`${events}&when=past`]: list([]) });

        return render(await BusinessPage({ params: Promise.resolve({ businessId: '7' }) }));
    }

    it('asks the owner for a missing town, and nobody else', async () => {
        const { unmount } = await open(physical, '1');

        expect(screen.getByText(prompt)).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Choose town for Griot Book Club' })).toHaveAttribute(
            'href',
            '/account/brand-spaces/7/edit#brand-space-edit-place',
        );
        unmount();

        await open(physical, '2');
        expect(screen.queryByText(prompt)).toBeNull();
    });

    it('shows the saved town with the address instead', async () => {
        await open({ ...physical, place: { id: 4, name: 'Leeds', region: 'England', country: 'United Kingdom' } }, '1');

        expect(screen.queryByText(prompt)).toBeNull();
        expect(screen.getByText('Leeds, United Kingdom')).toBeInTheDocument();
    });
});

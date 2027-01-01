import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import BusinessesPage from '@/app/brand-spaces/page';
import { weaveWeeks, type LoomWeek } from '@/app/events/_lib/weeks';
import EventsPage from '@/app/events/page';
import { weaveQuizzes } from '@/app/quizzes/_components/QuizBlocks';
import QuizzesPage from '@/app/quizzes/page';
import { bookmarkAction } from '@/app/events/actions';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet, djangoPublicGet } from '@/lib/api/django-client';
import { parsePage } from '@/lib/pagination';

const refresh = vi.hoisted(() => vi.fn());

vi.mock('@/lib/api/access-token', () => ({ readAccessToken: vi.fn() }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn(), djangoPublicGet: vi.fn() }));
vi.mock('@/app/events/actions', () => ({ bookmarkAction: vi.fn(), removeBookmarkAction: vi.fn() }));
vi.mock('next/navigation', async (original) => ({ ...(await original<object>()), useRouter: () => ({ refresh }) }));
vi.mock('@/app/quizzes/actions', () => ({ checkDailyAnswerAction: vi.fn() }));

const pages = [
    { name: 'Quizzes', path: '/quizzes', Page: QuizzesPage },
    { name: 'Events', path: '/events', Page: EventsPage },
    { name: 'Brand Spaces', path: '/brand-spaces', Page: BusinessesPage },
];

const props = (page?: string) => ({ searchParams: Promise.resolve({ page }) });

const filterOptions = {
    topics: [{ name: 'General', slug: 'general', colour: '' }, { name: 'Music', slug: 'music', colour: 'music' }],
    periods: [{ name: 'Before 1500', slug: 'before-1500' }],
    tags: [{ name: 'Women’s football', slug: 'football' }],
    regions: [
        { code: 'africa', name: 'Africa', parent: null },
        { code: 'west-africa', name: 'West Africa', parent: 'africa' },
        { code: 'americas', name: 'The Americas', parent: null },
    ],
    countries: [
        { code: 'GH', name: 'Ghana', region: 'west-africa' },
        { code: 'ZZ', name: 'Nowhere yet', region: null },
    ],
};

function answer(results: unknown[], extra: Record<string, unknown> = {}) {
    vi.mocked(djangoGet).mockImplementation(async (path: string) => ({
        ok: true,
        status: 200,
        data: (path === '/quizzes/filters/' ? filterOptions : { count: results.length, next: null, previous: null, results, ...extra }) as never,
    }));
}

const quiz = { id: 1, title: 'Around the Continent', difficulty: 'easy', question_count: 5, tags: [{ id: 2, name: 'Geography' }] };

const event = {
    id: 1,
    organization_id: 7,
    organization_name: 'Griot Book Club',
    title: 'Book night',
    description: 'We read together.',
    category: 'arts_culture',
    start_at: '2027-01-01T19:00:00Z',
    end_at: '2027-01-01T20:00:00Z',
    timezone: 'Europe/London',
    location: { type: 'web', web_url: 'https://example.com/live', country: null, state: null, city: null, postcode: null, venue: null, street: null },
    cover_image_url: null,
    tickets_url: null,
    is_bookmarked: false,
    is_mine: false,
};

beforeEach(() => {
    vi.mocked(djangoGet).mockReset();
    vi.mocked(djangoPublicGet).mockResolvedValue({ ok: false, status: 404, fieldErrors: {}, message: 'Not found.' });
    vi.mocked(readAccessToken).mockResolvedValue('token');
});

describe.each(pages)('$name', ({ name, path, Page }) => {
    it('asks signed-out visitors to log in without calling the API', async () => {
        vi.mocked(readAccessToken).mockResolvedValue(null);

        render(await Page(props()));

        expect(screen.getByRole('link', { name: 'Log in' })).toHaveAttribute('href', `/login?callbackUrl=${encodeURIComponent(path)}`);
        expect(djangoGet).not.toHaveBeenCalled();
    });

    it('says so when there is nothing to list', async () => {
        answer([]);

        render(await Page(props()));

        expect(screen.getByRole('heading', { level: 1, name })).toBeInTheDocument();
        expect(screen.queryByRole('list')).not.toBeInTheDocument();
    });

    it('shows the error when the API fails', async () => {
        vi.mocked(djangoGet).mockResolvedValue({ ok: false, status: 503, fieldErrors: {}, message: 'The service is unavailable.' });

        render(await Page(props()));

        expect(screen.getByRole('alert')).toHaveTextContent('The service is unavailable.');
    });

    it('links back from a page past the end', async () => {
        answer([], { count: 3 });

        render(await Page(props('9')));

        expect(screen.getByRole('link', { name: 'Back to the first page' })).toHaveAttribute('href', path);
    });
});

it('gives signed-out visitors the question of the day', async () => {
    vi.mocked(readAccessToken).mockResolvedValue(null);
    vi.mocked(djangoPublicGet).mockResolvedValue({
        ok: true,
        status: 200,
        data: { quiz, question: { id: 20, text: 'Who makes adire?', choices: [{ id: 78, text: 'Yoruba', image_url: null }] } },
    });

    render(await QuizzesPage(props()));

    expect(screen.getByRole('heading', { level: 2, name: 'Who makes adire?' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Log in' })).toHaveAttribute('href', '/login?callbackUrl=%2Fquizzes');
});

it('shows how the player has done on each quiz', async () => {
    const scored = { ...quiz, best_correct_count: 3, best_total_questions: 4 };

    answer([
        { ...scored, has_attempt_in_progress: false },
        { ...scored, id: 2, best_correct_count: 0, has_attempt_in_progress: true },
        { ...quiz, id: 3, best_correct_count: null, best_total_questions: null, has_attempt_in_progress: true },
        { ...quiz, id: 4, best_correct_count: null, best_total_questions: null, has_attempt_in_progress: false },
    ]);

    render(await QuizzesPage(props()));

    const text = within(screen.getByRole('list', { name: 'Quizzes' }))
        .getAllByRole('listitem')
        .map((item) => item.querySelector('.cloth-block__progress')?.textContent);

    // Two five-part blocks fit in a row, so the order stays as it was.
    expect(text).toEqual(['Your best: 3 of 4', 'Not finished. Your best: 0 of 4', 'Not finished', undefined]);
});

it('orders quizzes the way the rows are drawn', () => {
    const sized = [15, 5, 8, 8, 3, 8, 15].map((question_count, index) => ({ ...quiz, id: index + 1, question_count }));

    // Rows: half and two quarters, three thirds, half.
    expect(weaveQuizzes(sized).map(({ id }) => id)).toEqual([1, 2, 5, 3, 4, 6, 7]);
});

it.each([
    [1, '3'],
    [5, '3'],
    [6, '4'],
    [10, '4'],
    [11, '6'],
    [15, '6'],
])('gives a quiz with %i questions %s of the twelve parts of a row', async (question_count, size) => {
    answer([{ ...quiz, question_count }]);

    render(await QuizzesPage(props()));

    expect(within(screen.getByRole('list', { name: 'Quizzes' })).getByRole('listitem')).toHaveStyle({ '--size': size });
});

it('weaves quizzes by topic and length, with page links', async () => {
    answer([quiz, { ...quiz, id: 2, title: 'Riddles', question_count: 1, tags: [] }], { count: 60, next: 'x', previous: 'x' });

    render(await QuizzesPage(props('2')));

    const [tagged, untagged] = within(screen.getByRole('list', { name: 'Quizzes' })).getAllByRole('listitem');
    expect(tagged).toHaveTextContent('Around the Continent');
    expect(tagged).toHaveTextContent('Geography quiz, easy, 5 questions');
    expect(tagged).toHaveClass('topic-history');
    expect(tagged).toHaveStyle({ '--size': '3' });
    expect(untagged).toHaveTextContent('Quiz, easy, 1 question');
    expect(untagged).toHaveClass('topic-none');
    expect(within(tagged!).getByRole('link', { name: 'Around the Continent' })).toHaveAttribute('href', '/quizzes/1');
    expect(vi.mocked(djangoGet).mock.calls[0]?.[0]).toBe('/quizzes/?page=2');
    expect(screen.getByRole('link', { name: 'Previous' })).toHaveAttribute('href', '/quizzes');
    expect(screen.getByRole('link', { name: 'Next' })).toHaveAttribute('href', '/quizzes?page=3');
});

it('shows the details of the pressed event', async () => {
    answer([
        event,
        {
            ...event,
            id: 2,
            title: 'Football',
            description: 'All levels.',
            category: 'sports_fitness',
            organization_name: null,
            start_at: '2027-01-02T11:00:00Z',
            end_at: '2027-01-02T13:00:00Z',
            timezone: 'Europe/Copenhagen',
            location: { type: 'physical', web_url: null, country: 'Denmark', state: null, city: 'Copenhagen', postcode: null, venue: null, street: null },
            tickets_url: 'https://example.com/tickets',
            is_bookmarked: true,
            is_mine: false,
        },
    ]);

    render(await EventsPage(props()));

    expect(screen.getByRole('heading', { level: 1, name: '2 things coming up' })).toBeInTheDocument();
    const week = within(screen.getByRole('region', { name: '28 December 2026 to 3 January 2027' }));
    expect(week.queryByRole('heading', { level: 3 })).not.toBeInTheDocument();
    const bookNight = week.getByRole('button', { name: /Fri 1 Jan, 19:00 London time\s*Book night/ });
    expect(bookNight).toHaveAttribute('aria-expanded', 'false');
    await userEvent.click(bookNight);
    expect(week.getByRole('heading', { level: 3, name: 'Book night' })).toBeInTheDocument();
    expect(week.getByText('Griot Book Club')).toBeInTheDocument();
    expect(week.getByRole('link', { name: 'Join online for Book night' })).toHaveAttribute('href', 'https://example.com/live');

    vi.mocked(bookmarkAction).mockResolvedValue({ ok: true, isBookmarked: true });
    await userEvent.click(week.getByRole('button', { name: 'Bookmark Book night' }));
    expect(await week.findByRole('button', { name: 'Bookmarked Book night. Remove bookmark' })).toBeInTheDocument();
    expect(bookmarkAction).toHaveBeenCalledWith(1);
    // So that closing and opening the details shows the new state.
    expect(refresh).toHaveBeenCalledTimes(1);

    const football = week.getByRole('button', { name: /Football/ });
    expect(football).toHaveClass('topic-history');
    expect(football).toHaveTextContent('Sports and fitness, Copenhagen, Denmark');
    await userEvent.click(football);

    expect(football).toHaveAttribute('aria-expanded', 'true');
    expect(bookNight).toHaveAttribute('aria-expanded', 'false');
    expect(week.getByRole('heading', { level: 3, name: 'Football' })).toBeInTheDocument();
    expect(week.queryByText(/Hosted by/)).not.toBeInTheDocument();
    expect(week.getByRole('link', { name: 'Get tickets for Football' })).toBeInTheDocument();
    expect(week.getByRole('button', { name: 'Bookmarked Football. Remove bookmark' })).toBeInTheDocument();

    await userEvent.click(football);
    expect(week.queryByRole('heading', { level: 3 })).not.toBeInTheDocument();
});

describe('quiz filters', () => {
    const open = (params: Record<string, string>) => QuizzesPage({ searchParams: Promise.resolve(params) });
    const field = (name: string) => screen.getByRole('combobox', { name });
    const more = () => screen.getByText('More filters').closest('details')!;

    function withoutChoices(results: unknown[]) {
        vi.mocked(djangoGet).mockImplementation(async (path: string) =>
            path === '/quizzes/filters/'
                ? { ok: false, status: 503, fieldErrors: {}, message: 'The service is unavailable.' }
                : { ok: true, status: 200, data: { count: results.length, next: null, previous: null, results } as never },
        );
    }

    it('offers what quizzes have, with places in groups', async () => {
        answer([quiz]);

        render(await open({}));

        expect(screen.getByRole('heading', { level: 1, name: 'Quizzes' })).toBeInTheDocument();
        expect(within(field('Topic')).getAllByRole('option').map((option) => option.textContent)).toEqual(['All topics', 'General', 'Music']);
        const africa = within(field('Place')).getByRole('group', { name: 'Africa' });
        expect(within(africa).getAllByRole('option').map((option) => option.textContent)).toEqual(['All of Africa', 'West Africa', 'Ghana']);
        expect(within(field('Place')).getByRole('option', { name: 'All of the Americas' })).toHaveValue('americas');
        expect(within(field('Place')).getByRole('option', { name: 'Nowhere yet' })).toHaveValue('ZZ');
        expect(more()).not.toHaveAttribute('open');
        expect(screen.queryByRole('link', { name: 'Clear filters' })).not.toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Filter quizzes' })).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Join with a code' })).toBeInTheDocument();
    });

    it('filters, counts, and keeps the filters in the page links', async () => {
        answer([quiz], { count: 30, next: 'x' });

        render(await open({ q: 'drum', topic: 'music', place: 'GH', difficulty: 'easy' }));

        expect(vi.mocked(djangoGet).mock.calls[0]?.[0]).toBe('/quizzes/?page=1&search=drum&tags=music&country=GH&difficulty=easy');
        expect(screen.getByRole('heading', { level: 1, name: '30 quizzes' })).toBeInTheDocument();
        expect(screen.getByText('Filtered by “drum”, Music, Ghana, easy.')).toBeInTheDocument();
        expect(screen.getByRole('searchbox', { name: 'Search for' })).toHaveValue('drum');
        expect(field('Topic')).toHaveDisplayValue('Music');
        expect(field('Place')).toHaveDisplayValue('Ghana');
        expect(field('Difficulty')).toHaveDisplayValue('Easy');
        expect(more()).not.toHaveAttribute('open');
        expect(screen.getByRole('link', { name: 'Next' })).toHaveAttribute('href', '/quizzes?q=drum&topic=music&place=GH&difficulty=easy&page=2');
        expect(screen.getByRole('link', { name: 'Clear filters' })).toHaveAttribute('href', '/quizzes');
        expect(screen.getByRole('button', { name: 'Change filters' })).toBeInTheDocument();
    });

    it.each<Record<string, string>>([{ length: 'short' }, { period: 'before-1500' }, { new: '1' }])('opens the other filters when one is set: %o', async (params) => {
        answer([quiz]);

        render(await open(params));

        expect(more()).toHaveAttribute('open');
        expect(screen.getByRole('heading', { level: 1, name: '1 quiz' })).toBeInTheDocument();
        expect(field('Length')).toHaveValue(params.length ?? '');
        expect(field('Period')).toHaveValue(params.period ?? '');
        expect(screen.getByRole<HTMLInputElement>('checkbox', { name: 'Not played yet' }).checked).toBe(Boolean(params.new));
    });

    it('shows a tag that a link set, keeps it in the form and can remove it', async () => {
        answer([quiz]);

        const { container } = render(await open({ tag: 'football', topic: 'music' }));

        expect(screen.getByText(/^Tagged: Women’s football/)).toBeInTheDocument();
        expect(container.querySelector('input[name="tag"]')).toHaveValue('football');
        expect(screen.getByRole('link', { name: 'Remove the tag Women’s football' })).toHaveAttribute('href', '/quizzes?topic=music');
    });

    it('names the place that was asked for on a quiz about many', async () => {
        const countries = [{ code: 'KE', name: 'Kenya' }, { code: 'GH', name: 'Ghana' }, { code: 'ZA', name: 'South Africa' }];
        answer([{ ...quiz, countries, regions: [] }]);

        render(await open({ place: 'west-africa' }));

        expect(screen.getByText('Geography quiz, Ghana and 2 more places, easy, 5 questions')).toBeInTheDocument();
    });

    it('says what found nothing, and keeps the form in view', async () => {
        answer([]);

        render(await open({ topic: 'music', place: 'KE' }));

        expect(screen.getByText('Nothing matches Music, Kenya. Try removing a filter.')).toBeInTheDocument();
        expect(field('Place')).toHaveDisplayValue('Kenya (no quizzes now)');
        expect(field('Place')).toHaveValue('KE');
        expect(screen.queryByRole('button', { name: 'Change filters' })).not.toBeInTheDocument();
    });

    it('says that there are no quizzes at all without filters', async () => {
        answer([]);

        render(await open({ topic: 'NOT A SLUG' }));

        expect(screen.getByText('No quizzes are published yet.')).toBeInTheDocument();
    });

    it('works without the choices, and keeps what was chosen', async () => {
        withoutChoices([quiz]);

        const { container } = render(await open({ topic: 'music', place: 'GH', period: 'before-1500' }));

        expect(screen.getByRole('link', { name: 'Around the Continent' })).toBeInTheDocument();
        expect(screen.queryByRole('combobox', { name: 'Topic' })).not.toBeInTheDocument();
        expect(field('Difficulty')).toBeInTheDocument();
        const hidden = [...container.querySelectorAll<HTMLInputElement>('input[type="hidden"]')].map(({ name, value }) => [name, value]);
        expect(hidden).toEqual([['topic', 'music'], ['place', 'GH'], ['period', 'before-1500']]);
    });

    it('comes back to the same filters after login', async () => {
        vi.mocked(readAccessToken).mockResolvedValue(null);

        render(await open({ topic: 'music', new: '1', page: '2' }));

        expect(screen.getByRole('link', { name: 'Log in' })).toHaveAttribute(
            'href',
            `/login?callbackUrl=${encodeURIComponent('/quizzes?topic=music&new=1&page=2')}`,
        );
        expect(screen.getByText('Log in to see quizzes filtered by Music, not played yet.')).toBeInTheDocument();
    });
});

describe('event filters', () => {
    const places = [
        { country: 'Ghana', city: 'Accra' },
        { country: 'United Kingdom', city: 'Leeds' },
    ];
    const open = (params: Record<string, string>) => EventsPage({ searchParams: Promise.resolve(params) });

    function events(results: unknown[], extra: Record<string, unknown> = {}) {
        vi.mocked(djangoGet).mockImplementation(async (path: string) => ({
            ok: true,
            status: 200,
            data: (path === '/events/places/' ? { results: places } : { count: results.length, next: null, previous: null, results, ...extra }) as never,
        }));
    }

    const listPath = () => vi.mocked(djangoGet).mock.calls[0]?.[0];

    it('narrows by topic and place, and keeps both in the page links', async () => {
        events([event], { count: 30, next: 'x' });

        render(await open({ topic: 'music', place: 'Leeds|United Kingdom' }));

        expect(listPath()).toBe('/events/?page=1&category=music&country=United+Kingdom&city=Leeds');
        expect(screen.getByRole('combobox', { name: 'Topic' })).toHaveDisplayValue('Music');
        expect(screen.getByRole('combobox', { name: 'Place' })).toHaveDisplayValue('Leeds');
        expect(screen.getByRole('link', { name: 'Next' })).toHaveAttribute('href', '/events?topic=music&place=Leeds%7CUnited+Kingdom&page=2');
        expect(screen.getByRole('link', { name: 'Clear filters' })).toHaveAttribute('href', '/events');
    });

    it.each([
        ['online', '/events/?page=1&location_type=web'],
        ['|Ghana', '/events/?page=1&country=Ghana'],
        ['nonsense', '/events/?page=1'],
    ])('reads the place %s', async (place, path) => {
        events([event]);

        render(await open({ place, topic: 'unknown' }));

        expect(listPath()).toBe(path);
    });

    it('offers to create an event, also when there are none', async () => {
        for (const [results, params] of [[[event], {}], [[], {}], [[], { topic: 'music' }]] as const) {
            events([...results]);
            const { unmount } = render(await open(params));

            expect(screen.getByRole('link', { name: 'Create event' })).toHaveAttribute('href', '/account/hosting/new');
            unmount();
        }
    });

    it('says what had no events, also for a place that is no longer offered', async () => {
        events([]);

        render(await open({ topic: 'music', place: 'Bristol|United Kingdom' }));

        expect(screen.getByText(/Nothing is coming up for “Music, Bristol, United Kingdom”/)).toBeInTheDocument();
        expect(screen.getByRole('combobox', { name: 'Place' })).toHaveDisplayValue('Bristol, United Kingdom');
    });
});

it('places events by day, and on another row when they share one', () => {
    const at = (id: number, start_at: string, end_at: string) => ({ ...event, id, start_at, end_at });
    const [first, second] = weaveWeeks([
        // Friday to Sunday, then one that shares Sunday, then one that ends at midnight.
        at(1, '2027-01-01T19:00:00Z', '2027-01-03T10:00:00Z'),
        at(2, '2027-01-03T22:00:00Z', '2027-01-04T04:00:00Z'),
        at(3, '2027-01-04T20:00:00Z', '2027-01-05T00:00:00Z'),
        at(4, '2027-01-05T09:00:00Z', '2027-01-05T10:00:00Z'),
    ]);

    const places = (week?: LoomWeek) => week?.events.map(({ id, column, span, row }) => [id, column, span, row]);
    expect(places(first)).toEqual([[1, 5, 3, 1], [2, 7, 1, 2]]);
    expect(first?.rows).toBe(2);
    expect(second?.label).toBe('4 to 10 January 2027');
    expect(places(second)).toEqual([[3, 1, 1, 1], [4, 2, 1, 1]]);
});

it('places events by the day where they are', () => {
    const at = (id: number, timezone: string, start_at: string, end_at: string) => ({ ...event, id, timezone, start_at, end_at, location: { ...event.location, type: 'physical' as const } });
    // In the order in which they start, as Django sends them. In UTC the second one is on Monday 4 January.
    const [first, second, ...rest] = weaveWeeks([
        at(1, 'Pacific/Kiritimati', '2027-01-03T20:00:00Z', '2027-01-03T22:00:00Z'), // Monday 10:00
        at(2, 'America/Los_Angeles', '2027-01-04T04:00:00Z', '2027-01-04T08:00:00Z'), // Sunday 20:00 to midnight
    ]);

    expect(rest).toEqual([]);
    expect([first?.id, second?.id]).toEqual(['2026-12-28', '2027-01-04']);
    expect(first?.events).toMatchObject([{ id: 2, time: '20:00', column: 7, span: 1 }]);
    expect(first?.events[0]?.day).toMatch(/^Sun,? 3 Jan$/);
    expect(second?.events).toMatchObject([{ id: 1, time: '10:00', column: 1, span: 1 }]);
    // Nobody can see where an online event is, so its block says whose time it is.
    const online = weaveWeeks([{ ...at(3, 'America/New_York', '2027-01-06T01:00:00Z', '2027-01-06T02:00:00Z'), location: event.location }]);
    expect(online[0]?.events[0]).toMatchObject({ time: '20:00 New York time', column: 2 });
});

const business = { id: 1, name: 'Club Sankofa', description: 'Two rooms.', organization_type: 'night_club', is_online_only: false, physical_address: '22 High Street' };

it('puts businesses in a row for their kind', async () => {
    answer([business, { ...business, id: 2, name: 'Pantry', organization_type: 'retail_store', is_online_only: true, physical_address: null }]);

    render(await BusinessesPage(props()));

    const music = screen.getByRole('region', { name: 'Music' });
    expect(music).toHaveClass('topic-music');
    expect(within(music).getByRole('listitem')).toHaveTextContent('Night Club, 22 High Street');
    const shops = screen.getByRole('region', { name: 'Shops' });
    expect(shops).toHaveClass('topic-none');
    expect(within(shops).getByRole('listitem')).toHaveTextContent('Retail Store, online only');
    expect(screen.queryByRole('region', { name: 'Hair and style' })).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Add your Brand Space' })).toHaveAttribute('href', '/account/brand-spaces/new');
});

it('searches businesses and keeps the search in the page links', async () => {
    const searchProps = { searchParams: Promise.resolve({ search: ' hair & beauty ', kind: 'hair_style' }) };
    answer([business], { count: 30, next: 'x' });

    const { unmount } = render(await BusinessesPage(searchProps));

    expect(vi.mocked(djangoGet).mock.calls[0]?.[0]).toBe('/organizations/?ordering=name&page=1&search=hair+%26+beauty&kind=hair_style');
    expect(screen.getByRole('searchbox', { name: 'Name, place or what they do' })).toHaveValue('hair & beauty');
    expect(screen.getByRole('combobox', { name: 'Kind' })).toHaveDisplayValue('Hair and style');
    expect(screen.getByRole('link', { name: 'Next' })).toHaveAttribute('href', '/brand-spaces?search=hair+%26+beauty&kind=hair_style&page=2');
    unmount();

    answer([]);
    render(await BusinessesPage(searchProps));

    expect(screen.getByText(/No Brand Space matches “hair & beauty” in Hair and style/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Clear filters' })).toHaveAttribute('href', '/brand-spaces');
});

it('ignores a kind that does not exist, and says when a kind is empty', async () => {
    answer([business]);
    const { unmount } = render(await BusinessesPage({ searchParams: Promise.resolve({ kind: 'nonsense' }) }));
    expect(vi.mocked(djangoGet).mock.calls[0]?.[0]).toBe('/organizations/?ordering=name&page=1');
    expect(screen.queryByRole('link', { name: 'Clear filters' })).not.toBeInTheDocument();
    unmount();

    answer([]);
    render(await BusinessesPage({ searchParams: Promise.resolve({ kind: 'shops' }) }));
    expect(screen.getByText('There are no Brand Spaces in Shops yet.')).toBeInTheDocument();
});

it('falls back to page 1 for a bad page number', () => {
    expect(['3', undefined, '0', '-1', 'abc', ['2', '5']].map(parsePage)).toEqual([3, 1, 1, 1, 1, 2]);
});

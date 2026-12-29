import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import SearchPage from '@/app/search/page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';

import { member } from '../members/fixtures';

vi.mock('@/lib/api/access-token', () => ({ readAccessToken: vi.fn() }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn() }));
vi.mock('@/app/members/actions', () => ({ followAction: vi.fn(), unfollowAction: vi.fn() }));
vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock('next/form', () => ({ default: (props: React.FormHTMLAttributes<HTMLFormElement>) => <form {...props} /> }));

const event = (id: number) => ({
    id,
    organization_id: null,
    organization_name: null,
    title: `Event ${id}`,
    description: '',
    category: 'music',
    start_at: '2099-01-01T19:00:00Z',
    end_at: '2099-01-01T20:00:00Z',
    timezone: 'Africa/Lagos',
    location: { type: 'physical', web_url: null, country: 'Ghana', state: null, city: 'Accra', postcode: '1', venue: null, street: null },
    cover_image_url: null,
    tickets_url: null,
    is_bookmarked: false,
    is_mine: false,
});
const business = {
    id: 7,
    owner_id: 1,
    name: 'Kente & Co.',
    description: 'Cloth.',
    organization_type: 'retail_store',
    is_online_only: false,
    physical_address: '1 High Street',
    place: { id: 1, name: 'Accra', region: 'Greater Accra', country: 'Ghana' },
    logo_url: null,
    cover_image_url: null,
    created_at: '',
    updated_at: '',
};
const quiz = { id: 3, title: 'Music legends', difficulty: 'easy', question_count: 4, tags: [{ id: 1, name: 'Music' }] };

type Answer = { count?: number; results?: unknown[]; next?: string | null } | { status: number; fieldErrors?: Record<string, string[]>; message: string };

/** Answer the lists by name. The two place lists always work. */
function api(answers: { events?: Answer; organizations?: Answer; quizzes?: Answer; members?: Answer }) {
    vi.mocked(djangoGet).mockImplementation(async (path: string) => {
        if (path.endsWith('/places/')) {
            const results = path.startsWith('/events') ? [{ country: 'Ghana', city: 'Accra' }] : [{ country: 'Ghana', city: 'Accra' }, { country: 'Brazil', city: 'Salvador' }];

            return { ok: true, status: 200, data: { results } as never };
        }

        const answer = answers[path.split('/')[1] as keyof typeof answers] ?? {};

        if ('message' in answer) {
            return { ok: false, fieldErrors: {}, ...answer };
        }

        const results = answer.results ?? [];

        return { ok: true, status: 200, data: { count: results.length, next: null, previous: null, ...answer, results } as never };
    });
}

/** The list requests, without the place lists. */
const requests = () => vi.mocked(djangoGet).mock.calls.map(([path]) => path).filter((path) => !path.endsWith('/places/')).sort();

async function open(searchParams: Record<string, string>) {
    return render(await SearchPage({ searchParams: Promise.resolve(searchParams) }));
}

const typeFilter = () => screen.queryByRole('navigation', { name: 'Content type' });

beforeEach(() => {
    vi.mocked(djangoGet).mockReset();
    vi.mocked(readAccessToken).mockResolvedValue('token');
});
afterEach(cleanup);

describe('/search', () => {
    it('asks a signed-out visitor to log in and keeps the search', async () => {
        vi.mocked(readAccessToken).mockResolvedValue(null);
        await open({ q: 'jollof', type: 'events', page: '2' });

        expect(screen.getByRole('link', { name: 'Log in' })).toHaveAttribute(
            'href',
            `/login?callbackUrl=${encodeURIComponent('/search?q=jollof&type=events&page=2')}`,
        );
        expect(djangoGet).not.toHaveBeenCalled();
    });

    it.each([{}, { type: 'events' }, { q: '  ' }])('shows the form and the three lists for %o, and searches for nothing', async (params) => {
        api({});
        await open(params as Record<string, string>);

        expect(screen.getByRole('search')).toBeInTheDocument();
        expect(within(screen.getByRole('navigation', { name: 'Browse everything' })).getAllByRole('link').map((link) => link.getAttribute('href'))).toEqual([
            '/events',
            '/brand-spaces',
            '/quizzes',
        ]);
        expect(screen.queryByRole('link', { name: 'Clear search' })).toBeNull();
        expect(requests()).toEqual([]);
    });

    it('shows up to four of each type, with counts and links to the rest', async () => {
        api({ events: { count: 12, results: [1, 2, 3, 4].map(event) }, organizations: { results: [business] }, quizzes: { results: [quiz] } });
        await open({ q: 'music' });

        expect(requests()).toEqual([
            '/events/?search=music&page=1&page_size=4',
            '/members/?search=music&page=1&page_size=4',
            '/organizations/?ordering=name&search=music&page=1&page_size=4',
            '/quizzes/?search=music&page=1&page_size=4',
        ]);
        expect(screen.getAllByRole('heading', { level: 2 }).map((heading) => heading.textContent)).toEqual(['Events', 'Brand Spaces', 'Quizzes']);
        expect(within(typeFilter()!).getAllByRole('link').map((link) => link.textContent)).toEqual(['All 14', 'Events 12', 'Brand Spaces 1', 'Quizzes 1']);
        expect(within(typeFilter()!).getByRole('link', { name: 'All 14' })).toHaveAttribute('aria-current', 'page');
        expect(screen.getByRole('link', { name: 'See all 12 events' })).toHaveAttribute('href', '/search?q=music&type=events');
        expect(screen.getAllByRole('link', { name: /^See all/ })).toHaveLength(1);
        expect(screen.getByText('Retail Store, Accra, Ghana')).toBeInTheDocument();
        expect(screen.getByRole('searchbox', { name: 'Search for' })).toHaveValue('music');
    });

    it('lists one type in full and only counts the others', async () => {
        api({ events: { count: 41, results: [event(1)], next: 'x' }, organizations: { count: 2, results: [business] }, quizzes: {} });
        await open({ q: 'music', type: 'events', page: '2' });

        expect(requests()).toEqual([
            '/events/?search=music&page=2&page_size=20',
            '/members/?search=music&page=1&page_size=1',
            '/organizations/?ordering=name&search=music&page=1&page_size=1',
            '/quizzes/?search=music&page=1&page_size=1',
        ]);
        expect(screen.getByRole('link', { name: 'Next' })).toHaveAttribute('href', '/search?q=music&type=events&page=3');
        expect(screen.queryByText('Kente & Co.')).toBeNull();
        expect(within(typeFilter()!).getByRole('link', { name: 'Events 41' })).toHaveAttribute('aria-current', 'page');
        expect(within(typeFilter()!).getByRole('link', { name: 'Brand Spaces 2' })).toHaveAttribute('href', '/search?q=music&type=brand-spaces');
        expect(document.querySelector('input[name="type"]')).toHaveValue('events');
    });

    it('finds people, each with a link and a follow button', async () => {
        const people = [member(), member({ username: 'kwame', name: 'Kwame Mensah', is_private: true, follow_state: 'requested' })];
        api({ members: { count: 9, results: people } });
        const { unmount } = await open({ q: 'am' });
        const section = within(screen.getByRole('region', { name: 'People' }));

        expect(section.getByRole('link', { name: 'Amara Okafor' })).toHaveAttribute('href', '/members/amara');
        expect(section.getByRole('button', { name: 'Follow Amara Okafor' })).toBeInTheDocument();
        expect(section.getByRole('button', { name: /^Requested/ })).toBeInTheDocument();
        expect(section.getByRole('link', { name: 'See all 9 people' })).toHaveAttribute('href', '/search?q=am&type=people');
        unmount();

        await open({ q: 'am', type: 'people', page: '2' });
        expect(requests()).toContain('/members/?search=am&page=2&page_size=20');
        expect(screen.getByRole('link', { name: 'Amara Okafor' })).toBeInTheDocument();
    });

    it.each([
        ['Amara Okafor', ['People', 'Events']],
        ['AMARA', ['People', 'Events']],
        ['am', ['Events', 'People']],
    ])('puts people first only for a whole name or username: %s', async (q, headings) => {
        api({ events: { results: [event(1)] }, members: { results: [member()] } });
        await open({ q });

        expect(screen.getAllByRole('heading', { level: 2 }).map((heading) => heading.textContent)).toEqual(headings);
    });

    it('says why there are no people for one letter', async () => {
        api({ quizzes: { results: [quiz] } });
        await open({ q: 'a' });

        expect(requests().some((path) => path.startsWith('/members/'))).toBe(false);
        expect(screen.getByText('People are only found by a word of at least 2 letters.')).toBeInTheDocument();
    });

    it('leaves quizzes out when a place is set, also when they were asked for', async () => {
        api({ events: { results: [event(1)] }, organizations: { results: [business] } });
        await open({ place: 'Accra', type: 'quizzes' });

        expect(requests()).toEqual(['/events/?place=Accra&page=1&page_size=4', '/organizations/?ordering=name&place=Accra&page=1&page_size=4']);
        expect(screen.getByText('Place search covers events and Brand Spaces only.')).toBeInTheDocument();
        expect(within(typeFilter()!).queryByRole('link', { name: /Quizzes/ })).toBeNull();
        expect(within(typeFilter()!).getByRole('link', { name: /All/ })).toHaveAttribute('aria-current', 'page');
    });

    it('shows only events when a date is set, without a type filter', async () => {
        api({ events: { results: [event(1)] } });
        await open({ date: 'custom', from: '2099-01-01', to: '2099-01-02', type: 'brand-spaces' });

        expect(requests()).toEqual(['/events/?date_from=2099-01-01&date_to=2099-01-02&page=1&page_size=20']);
        expect(screen.getByText('Only events have a date, so Brand Spaces, quizzes and people are not shown.')).toBeInTheDocument();
        expect(typeFilter()).toBeNull();
        expect(screen.getByText('Event 1')).toBeInTheDocument();
    });

    it('explains reversed dates and does not search', async () => {
        api({});
        await open({ date: 'custom', from: '2099-01-02', to: '2099-01-01' });

        expect(screen.getByRole('alert')).toHaveTextContent('The end date is before the start date.');
        expect(screen.getByLabelText('To')).toHaveAccessibleDescription('The end date is before the start date.');
        expect(requests()).toEqual([]);
        expect(screen.getByRole('link', { name: 'Clear search' })).toBeInTheDocument();
    });

    it('says once that it does not know a place, and shows no results', async () => {
        const unknown = { status: 400, fieldErrors: { place: ['Unknown.'] }, message: 'Please check the highlighted fields.' };
        api({ events: unknown, organizations: unknown });
        await open({ q: 'music', place: 'Atlantis' });

        const message = 'We do not know a place called “Atlantis”. Check the spelling, or try the nearest larger town.';

        expect(screen.getAllByRole('alert')).toHaveLength(1);
        expect(screen.getByLabelText('Town, city or country')).toHaveAccessibleDescription(message);
        expect(typeFilter()).toBeNull();
        expect(screen.queryByRole('heading', { level: 2 })).toBeNull();
    });

    it('shows the other types when one fails', async () => {
        api({ events: { status: 503, message: 'The service is unavailable.' }, organizations: { results: [business] }, quizzes: {} });
        await open({ q: 'cloth' });

        expect(within(screen.getByRole('region', { name: 'Events' })).getByRole('alert')).toHaveTextContent('The service is unavailable.');
        expect(screen.getByRole('link', { name: 'Kente & Co.' })).toBeInTheDocument();
        expect(within(typeFilter()!).getAllByRole('link').map((link) => link.textContent)).toEqual(['All', 'Events', 'Brand Spaces 1']);
    });

    it('repeats a search that finds nothing, keeps the form and mentions ended events only with a date', async () => {
        api({});
        const { unmount } = await open({ q: 'zzz', place: 'Accra' });

        expect(screen.getByRole('heading', { level: 1, name: '“zzz” in Accra' })).toBeInTheDocument();
        expect(screen.getByText(/^Nothing found\. Try other words or another place, or search with less\./)).toBeInTheDocument();
        expect(typeFilter()).toBeNull();
        expect(screen.queryByRole('button', { name: 'Change search' })).toBeNull();
        expect(screen.getByRole('search')).toBeInTheDocument();
        unmount();

        await open({ date: 'today' });
        expect(screen.getByRole('heading', { level: 1, name: 'Events today' })).toBeInTheDocument();
        expect(screen.getByText(/Nothing found\. Try other dates\. Events that have ended are not included\./)).toBeInTheDocument();
    });

    it('says so when the chosen type has nothing but another has', async () => {
        api({ events: {}, organizations: { results: [business] }, quizzes: {} });
        await open({ q: 'cloth', type: 'events' });

        expect(screen.getByText('No events found. Try other words.')).toBeInTheDocument();
        expect(within(typeFilter()!).getByRole('link', { name: 'Brand Spaces 1' })).toBeInTheDocument();
    });

    it('keeps the capitals of the name inside a sentence', async () => {
        api({ events: { results: [event(1)] }, organizations: {}, quizzes: {} });
        const { unmount } = await open({ q: 'cloth', type: 'brand-spaces' });
        expect(screen.getByText('No Brand Spaces found. Try other words.')).toBeInTheDocument();
        unmount();

        api({ organizations: { count: 5, results: [business] } });
        await open({ q: 'cloth' });
        expect(screen.getByRole('link', { name: 'See all 5 Brand Spaces' })).toHaveAttribute('href', '/search?q=cloth&type=brand-spaces');
    });

    it('has one button for the form above results, which starts on the words and closes for a new search', async () => {
        api({ events: { results: [event(1)] } });
        const { container, rerender } = await open({ q: 'music' });
        const isOpen = () => container.querySelector('.form-collapse')!.getAttribute('data-open');

        expect(isOpen()).toBe('false');
        await userEvent.click(screen.getByRole('button', { name: 'Change search' }));
        expect(isOpen()).toBe('true');
        expect(screen.getByRole('searchbox', { name: 'Search for' })).toHaveFocus();

        rerender(await SearchPage({ searchParams: Promise.resolve({ q: 'dance' }) }));
        expect(isOpen()).toBe('false');
    });

    it('leaves the country out only when the search is for it', async () => {
        api({ events: { results: [event(1)] }, organizations: { results: [business] } });
        const { unmount } = await open({ place: 'GH' });

        expect(screen.getByText('Retail Store, Accra')).toBeInTheDocument();
        expect(screen.getByText(/^Music, .*, Accra$/)).toBeInTheDocument();
        unmount();

        await open({ place: 'accra' });
        expect(screen.getByText('Retail Store, Accra, Ghana')).toBeInTheDocument();
        expect(screen.getByText(/^Music, .*, Accra, Ghana$/)).toBeInTheDocument();
    });

    it('suggests places that have something, each once', async () => {
        api({});
        await open({});

        expect([...document.querySelectorAll('datalist option')].map((option) => option.getAttribute('value'))).toEqual([
            'Online',
            'Accra, Ghana',
            'Brazil',
            'Ghana',
            'Salvador, Brazil',
        ]);
    });
});

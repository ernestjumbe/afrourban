import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import SearchPage from '@/app/search/page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';

vi.mock('@/lib/api/access-token', () => ({ readAccessToken: vi.fn() }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn() }));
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
    location: { type: 'physical', web_url: null, country: 'Ghana', state: null, city: 'Accra', postcode: '1', venue: null, street: null },
    cover_image_url: null,
    tickets_url: null,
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
function api(answers: { events?: Answer; organizations?: Answer; quizzes?: Answer }) {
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
            '/businesses',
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
            '/organizations/?ordering=name&search=music&page=1&page_size=4',
            '/quizzes/?search=music&page=1&page_size=4',
        ]);
        expect(screen.getAllByRole('heading', { level: 2 }).map((heading) => heading.textContent)).toEqual(['Events', 'Businesses', 'Quizzes']);
        expect(within(typeFilter()!).getAllByRole('link').map((link) => link.textContent)).toEqual(['All 14', 'Events 12', 'Businesses 1', 'Quizzes 1']);
        expect(within(typeFilter()!).getByRole('link', { name: 'All 14' })).toHaveAttribute('aria-current', 'page');
        expect(screen.getByRole('link', { name: 'See all 12 events' })).toHaveAttribute('href', '/search?q=music&type=events');
        expect(screen.getAllByRole('link', { name: /^See all/ })).toHaveLength(1);
        expect(screen.getByText('Retail Store, Accra, Ghana')).toBeInTheDocument();
        expect(screen.getByRole('searchbox', { name: 'Words' })).toHaveValue('music');
    });

    it('lists one type in full and only counts the others', async () => {
        api({ events: { count: 41, results: [event(1)], next: 'x' }, organizations: { count: 2, results: [business] }, quizzes: {} });
        await open({ q: 'music', type: 'events', page: '2' });

        expect(requests()).toEqual([
            '/events/?search=music&page=2&page_size=20',
            '/organizations/?ordering=name&search=music&page=1&page_size=1',
            '/quizzes/?search=music&page=1&page_size=1',
        ]);
        expect(screen.getByRole('link', { name: 'Next' })).toHaveAttribute('href', '/search?q=music&type=events&page=3');
        expect(screen.queryByText('Kente & Co.')).toBeNull();
        expect(within(typeFilter()!).getByRole('link', { name: 'Events 41' })).toHaveAttribute('aria-current', 'page');
        expect(within(typeFilter()!).getByRole('link', { name: 'Businesses 2' })).toHaveAttribute('href', '/search?q=music&type=businesses');
        expect(document.querySelector('input[name="type"]')).toHaveValue('events');
    });

    it('leaves quizzes out when a place is set, also when they were asked for', async () => {
        api({ events: { results: [event(1)] }, organizations: { results: [business] } });
        await open({ place: 'Accra', type: 'quizzes' });

        expect(requests()).toEqual(['/events/?place=Accra&page=1&page_size=4', '/organizations/?ordering=name&place=Accra&page=1&page_size=4']);
        expect(screen.getByText('Quizzes have no place, so they are not shown.')).toBeInTheDocument();
        expect(within(typeFilter()!).queryByRole('link', { name: /Quizzes/ })).toBeNull();
        expect(within(typeFilter()!).getByRole('link', { name: /All/ })).toHaveAttribute('aria-current', 'page');
    });

    it('shows only events when a date is set, without a type filter', async () => {
        api({ events: { results: [event(1)] } });
        await open({ date: 'custom', from: '2099-01-01', to: '2099-01-02', type: 'businesses' });

        expect(requests()).toEqual(['/events/?date_from=2099-01-01&date_to=2099-01-02&page=1&page_size=20']);
        expect(screen.getByText('Only events have a date, so businesses and quizzes are not shown.')).toBeInTheDocument();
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
        expect(within(typeFilter()!).getAllByRole('link').map((link) => link.textContent)).toEqual(['All', 'Events', 'Businesses 1']);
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
        expect(within(typeFilter()!).getByRole('link', { name: 'Businesses 1' })).toBeInTheDocument();
    });

    it('has one button for the form above results, which starts on the words and closes for a new search', async () => {
        api({ events: { results: [event(1)] } });
        const { container, rerender } = await open({ q: 'music' });
        const isOpen = () => container.querySelector('.search-collapse')!.getAttribute('data-open');

        expect(isOpen()).toBe('false');
        await userEvent.click(screen.getByRole('button', { name: 'Change search' }));
        expect(isOpen()).toBe('true');
        expect(screen.getByRole('searchbox', { name: 'Words' })).toHaveFocus();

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

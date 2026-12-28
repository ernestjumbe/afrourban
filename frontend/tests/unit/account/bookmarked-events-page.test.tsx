import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import AccountEventsPage from '@/app/account/events/page';
import type { EventItem } from '@/app/events/_lib/schemas';
import { removeBookmarkAction } from '@/app/events/actions';
import { djangoGet } from '@/lib/api/django-client';

const refresh = vi.hoisted(() => vi.fn());

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh }) }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn() }));
vi.mock('@/app/events/actions', () => ({ bookmarkAction: vi.fn(), removeBookmarkAction: vi.fn() }));

const event = (id: number, title: string): EventItem => ({
    id,
    organization_id: null,
    organization_name: null,
    title,
    description: 'Come along.',
    category: 'music',
    start_at: '2099-01-10T19:00:00Z',
    end_at: '2099-01-10T22:00:00Z',
    timezone: 'Europe/London',
    location: { type: 'web', web_url: 'https://example.com/live', country: null, state: null, city: null, postcode: null, venue: null, street: null },
    cover_image_url: null,
    tickets_url: null,
    is_bookmarked: true,
    is_mine: false,
});

const NEWS = 'We tell you in your notifications when the time, place or title changes, or when an upcoming event is removed.';

/** The sentence is a paragraph of its own, with a link in it. */
function expectNews() {
    const link = within(screen.getByText(/We tell you in your/)).getByRole('link', { name: 'notifications' });

    expect(link).toHaveAttribute('href', '/notifications');
    expect(link.parentElement).toHaveTextContent(NEWS);
}

const list = (results: EventItem[], more = {}) => ({
    ok: true as const,
    status: 200,
    data: { count: results.length, next: null, previous: null, results, ...more },
});

const UPCOMING = '/events/bookmarks/?when=upcoming&page=1';
const PAST = '/events/bookmarks/?when=past&page=1';

/** Answer each path with its list. Anything else fails. */
function api(answers: Record<string, ReturnType<typeof list>>) {
    vi.mocked(djangoGet).mockImplementation(
        async (path: string) => (answers[path] ?? { ok: false, status: 503, fieldErrors: {}, message: 'The service is unavailable.' }) as never,
    );
}

const open = async (query = {}) => render(await AccountEventsPage({ searchParams: Promise.resolve(query) }));
const section = (name: string) => within(screen.getByRole('region', { name }));

beforeEach(() => {
    refresh.mockReset();
    vi.mocked(djangoGet).mockReset();
});

describe('/account/events', () => {
    it('shows both lists, and asks for nothing else', async () => {
        api({ [UPCOMING]: list([event(1, 'Afrobeats Night')]), [PAST]: list([event(2, 'Winter market')]) });
        await open();

        expect(section('Coming up').getByRole('link', { name: 'Afrobeats Night' })).toHaveAttribute('href', '/events/1');
        expect(section('Past').getByRole('link', { name: 'Winter market' })).toHaveAttribute('href', '/events/2');
        expectNews();
        // Staff cannot use the members API.
        expect(vi.mocked(djangoGet).mock.calls.map(([path]) => path)).toEqual([UPCOMING, PAST]);
    });

    it('keeps a row after its bookmark is removed, so that it can be undone', async () => {
        vi.mocked(removeBookmarkAction).mockResolvedValue({ ok: true, isBookmarked: false });
        api({ [UPCOMING]: list([event(1, 'Afrobeats Night')]), [PAST]: list([]) });
        await open();

        await userEvent.click(screen.getByRole('button', { name: 'Remove Afrobeats Night from your saved events' }));

        expect(await screen.findByRole('button', { name: 'Undo removing Afrobeats Night' })).toHaveFocus();
        expect(screen.getByText('Removed')).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Afrobeats Night' })).toBeInTheDocument();
        expect(refresh).not.toHaveBeenCalled();
    });

    it('says when a list is empty', async () => {
        api({ [UPCOMING]: list([]), [PAST]: list([event(2, 'Winter market')]) });
        const { unmount } = await open();
        expect(section('Coming up').getByText('No saved events are coming up.')).toBeInTheDocument();
        unmount();

        api({ [UPCOMING]: list([event(1, 'Afrobeats Night')]), [PAST]: list([]) });
        await open();
        expect(section('Past').getByText('No past events here yet.')).toBeInTheDocument();
    });

    it('says it once when there are no bookmarks at all', async () => {
        api({ [UPCOMING]: list([]), [PAST]: list([]) });
        await open();

        expect(screen.getByText(/You have not bookmarked any events yet\./)).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Find an event' })).toHaveAttribute('href', '/events');
        expectNews();
        expect(screen.queryByRole('region')).not.toBeInTheDocument();
    });

    it('gives each list its own pages, and keeps the page of the other', async () => {
        api({
            [UPCOMING]: list([event(1, 'Afrobeats Night')], { count: 21, next: 'x' }),
            '/events/bookmarks/?when=past&page=3': list([], { count: 21, previous: 'x' }),
        });
        await open({ past: '3' });

        expect(section('Coming up').getByRole('link', { name: 'Next' })).toHaveAttribute('href', '/account/events?past=3&upcoming=2#upcoming');
        expect(section('Past').getByText('There are no events on this page of the list.')).toBeInTheDocument();
        expect(section('Past').getByRole('link', { name: 'Previous' })).toHaveAttribute('href', '/account/events?past=2#past');
    });

    it('shows one list when the other fails', async () => {
        api({ [PAST]: list([event(2, 'Winter market')]) });
        await open();

        expect(section('Coming up').getByRole('alert')).toHaveTextContent('The service is unavailable.');
        expect(section('Past').getByRole('link', { name: 'Winter market' })).toBeInTheDocument();
    });
});

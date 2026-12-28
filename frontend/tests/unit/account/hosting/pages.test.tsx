import { cleanup, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn(), djangoSend: vi.fn() }));
vi.mock('next/cache', () => ({ revalidatePath: vi.fn() }));
vi.mock('next/navigation', () => ({
    redirect: vi.fn(),
    useRouter: () => ({ refresh: vi.fn() }),
    notFound: () => {
        throw new Error('NOT_FOUND');
    },
}));

import EditEventPage from '@/app/account/hosting/[eventId]/edit/page';
import NewEventPage from '@/app/account/hosting/new/page';
import HostingPage from '@/app/account/hosting/page';
import type { EventItem } from '@/app/events/_lib/schemas';
import { djangoGet } from '@/lib/api/django-client';

import { event, mareHall, onlineEvent } from './fixtures';

const UPCOMING = '/events/mine/?when=upcoming&page=1';
const PAST = '/events/mine/?when=past&page=1';
const ADDRESSES = '/events/addresses/';
const businesses = (page: number) => `/organizations/?owner_scope=mine&page_size=100&page=${page}`;
const page = (results: unknown[], more = {}) => ({ count: results.length, next: null, previous: null, results, ...more });

/** Answer each path with its data. A number is a failure with that status. */
function api(answers: Record<string, unknown>) {
    vi.mocked(djangoGet).mockImplementation(async (path: string) => {
        const data = answers[path] ?? 503;

        return (typeof data === 'number'
            ? { ok: false, status: data, fieldErrors: {}, message: 'The service is unavailable.' }
            : { ok: true, status: 200, data }) as never;
    });
}

beforeEach(() => vi.mocked(djangoGet).mockReset());
afterEach(cleanup);

describe('/account/hosting', () => {
    const open = async (query = {}) => render(await HostingPage({ searchParams: Promise.resolve(query) }));
    const section = (name: string) => within(screen.getByRole('region', { name }));

    it('lists coming and past events, each with a link to edit it', async () => {
        api({ [UPCOMING]: page([event], { count: 21, next: 'x' }), [PAST]: page([{ ...event, id: 2, title: 'Winter market' }]) });
        await open();

        expect(section('Coming up').getByRole('link', { name: 'Edit Afrobeats Night' })).toHaveAttribute('href', '/account/hosting/12/edit');
        expect(section('Past').getByRole('link', { name: 'Edit Winter market' })).toHaveAttribute('href', '/account/hosting/2/edit');
        expect(section('Coming up').getByRole('link', { name: 'Next' })).toHaveAttribute('href', '/account/hosting?upcoming=2#upcoming');
        expect(screen.getByRole('link', { name: 'Create event' })).toHaveAttribute('href', '/account/hosting/new');
    });

    it('says when, where, what kind and for whom', async () => {
        api({ [UPCOMING]: page([event, { ...onlineEvent, id: 3, organization_id: 5, organization_name: 'Mama Put' }]), [PAST]: page([]) });
        await open();

        expect(section('Coming up').getByText('Sun, 10 Jan 2027, 18:00, Lagos, Nigeria')).toBeInTheDocument();
        expect(section('Coming up').getByText('Music, hosted by you')).toBeInTheDocument();
        expect(section('Coming up').getByText('Sat, 10 Jul 2027, 18:00 London time, Online')).toBeInTheDocument();
        expect(section('Coming up').getByText('Music, hosted by Mama Put')).toBeInTheDocument();
    });

    it('says once that nothing could be loaded, and for one list in its own section', async () => {
        api({});
        await open();
        expect(screen.getAllByRole('alert')).toHaveLength(1);
        expect(screen.queryByRole('region')).toBeNull();
        cleanup();

        api({ [UPCOMING]: page([event]) });
        await open();
        expect(section('Past').getByRole('alert')).toBeInTheDocument();
        expect(section('Coming up').queryByRole('alert')).toBeNull();
    });

    it('says when one list or both are empty', async () => {
        api({ [UPCOMING]: page([]), [PAST]: page([event]) });
        await open();
        expect(section('Coming up').getByText('You have no events coming up.')).toBeInTheDocument();
        cleanup();

        api({ [UPCOMING]: page([]), [PAST]: page([]) });
        await open();
        expect(screen.getByText(/You have not created an event yet/)).toBeInTheDocument();
        expect(screen.queryByRole('region')).not.toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Create event' })).toBeInTheDocument();
    });
});

describe('/account/hosting/new', () => {
    const open = async () => render(await NewEventPage());
    const hosts = () => within(screen.getByLabelText('Host')).getAllByRole('option').map((option) => option.textContent);

    it('offers every business, also those on the next page, and the addresses', async () => {
        api({
            [ADDRESSES]: { available: true, results: [mareHall] },
            [businesses(1)]: page([{ id: 5, name: 'Mama Put' }], { next: 'x' }),
            [businesses(2)]: page([{ id: 6, name: 'Kente Cuts' }]),
        });
        await open();

        expect(hosts()).toEqual(['Yourself', 'Kente Cuts', 'Mama Put']);
        expect(screen.getByText(/Choose an address you used before/)).toBeInTheDocument();
    });

    it('still opens when the addresses do not load', async () => {
        api({ [businesses(1)]: page([]) });
        await open();

        expect(screen.getByRole('button', { name: 'Create event' })).toBeInTheDocument();
        expect(screen.queryByLabelText('Host')).toBeNull();
        expect(screen.queryByRole('alert')).toBeNull();
    });

    it('says when a business cannot be chosen, because the host is final', async () => {
        api({ [ADDRESSES]: { available: true, results: [] }, [businesses(1)]: page([{ id: 5, name: 'Mama Put' }], { next: 'x' }) });
        await open();

        expect(screen.getByRole('alert')).toHaveTextContent('Your Brand Spaces could not be loaded');
        expect(screen.queryByLabelText('Host')).toBeNull();
    });
});

describe('/account/hosting/[eventId]/edit', () => {
    const open = async (saved: EventItem | number, query = {}, eventId = '12') => {
        api({ '/events/12/': saved, [ADDRESSES]: { available: true, results: [] } });

        return render(await EditEventPage({ params: Promise.resolve({ eventId }), searchParams: Promise.resolve(query) }));
    };

    it('shows the event, its cover image and a link to its page', async () => {
        await open({ ...event, organization_id: 5, organization_name: 'Mama Put' });

        expect(screen.getByRole('heading', { name: 'Afrobeats Night' })).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'See the event page' })).toHaveAttribute('href', '/events/12');
        expect(screen.getByRole('region', { name: 'Cover image' })).toBeInTheDocument();
        // The rules for the file stand once, and the label only repeats the heading.
        expect(screen.getAllByText(/WebP/i).map((rules) => rules.textContent)).toEqual(['JPEG, PNG or WebP, up to 10 MB.']);
        expect(screen.getByRole('group', { name: 'Cover image' }).querySelector('legend')).toHaveClass('sr-only');
        expect(screen.getByLabelText('Starts')).toHaveValue('2027-01-10T18:00');
        expect(screen.getByText('Mama Put')).toBeInTheDocument();
        expect(screen.queryByText(/Event created/)).toBeNull();
    });

    it('says that a new event was created', async () => {
        await open(event, { created: '1' });

        expect(screen.getByText('Event created. You can add a cover image now.')).toBeInTheDocument();
    });

    it('is not found for anyone else, staff too, and for a wrong address', async () => {
        await expect(open({ ...event, is_mine: false })).rejects.toThrow('NOT_FOUND');
        await expect(open(404)).rejects.toThrow('NOT_FOUND');
        await expect(open(event, {}, 'new-ish')).rejects.toThrow('NOT_FOUND');
    });
});

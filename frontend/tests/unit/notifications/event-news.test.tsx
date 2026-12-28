import { render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { EventChanged, NotificationItem, PeopleNews } from '@/app/notifications/_lib/schemas';
import { markReadAction } from '@/app/notifications/actions';
import NotificationsPage from '@/app/notifications/page';
import { djangoGet } from '@/lib/api/django-client';

import { listOf, member, ok } from '../members/fixtures';
import { changedEvent, removedEvent } from './fixtures';

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn() }));
vi.mock('@/app/notifications/actions', () => ({ markReadAction: vi.fn() }));
vi.mock('@/app/members/actions', () => ({ acceptAction: vi.fn(), declineAction: vi.fn(), followAction: vi.fn(), unfollowAction: vi.fn() }));

type Facts = EventChanged['event']['new'];
type Case = [name: string, changed: EventChanged['event']['changed'], before: Partial<Facts>, after: Partial<Facts>, heading: string, lines: string[]];

const LAGOS = { type: 'physical', venue: 'The Shrine', city: 'Lagos', country: 'Nigeria' };
const ONLINE = { type: 'web', venue: null, city: null, country: null };
const LATER = { start_at: '2027-01-09T19:00:00Z', end_at: '2027-01-09T23:00:00Z' };

const CASES: Case[] = [
    ['the title', ['title'], { title: 'Afrobeat Night' }, {}, 'has a new name', ['It was called Afrobeat Night.']],
    ['the time', ['time'], {}, LATER, 'has a new time', ['New time: Sat, 9 Jan 2027, 19:00 to 23:00 local time', 'Before: Sat, 9 Jan 2027, 18:00 to 22:00 local time']],
    [
        'the time of an older one, saved before events had a time zone',
        ['time'],
        { timezone: 'UTC' },
        LATER,
        'has a new time',
        ['New time: Sat, 9 Jan 2027, 19:00 to 23:00 local time', 'Before: Sat, 9 Jan 2027, 18:00 to 22:00 UTC'],
    ],
    [
        'a move to another time zone at the same clock time, which is no new time',
        ['time', 'place'],
        {},
        { start_at: '2027-01-09T17:00:00Z', end_at: '2027-01-09T21:00:00Z', timezone: 'Africa/Lagos', place: LAGOS },
        'has moved',
        ['New place: The Shrine, Lagos, Nigeria', 'Before: Leeds, United Kingdom'],
    ],
    [
        'a move that keeps the moment, but not the clock time',
        ['place'],
        {},
        { timezone: 'Africa/Lagos', place: LAGOS },
        'has changed',
        [
            'New time: Sat, 9 Jan 2027, 19:00 to 23:00 local time',
            'Before: Sat, 9 Jan 2027, 18:00 to 22:00 local time',
            'New place: The Shrine, Lagos, Nigeria',
            'Before: Leeds, United Kingdom',
        ],
    ],
    [
        'the same for an older one in UTC, where only the way of writing differs',
        ['place'],
        { timezone: 'UTC' },
        { timezone: 'Africa/Lagos', place: LAGOS },
        'has moved',
        ['New place: The Shrine, Lagos, Nigeria', 'Before: Leeds, United Kingdom'],
    ],
    [
        'the time zone of an online event',
        ['time'],
        { place: ONLINE },
        { start_at: '2027-01-09T17:00:00Z', end_at: '2027-01-09T21:00:00Z', timezone: 'Africa/Lagos', place: ONLINE },
        'has a new time',
        ['New time: Sat, 9 Jan 2027, 18:00 to 22:00 Lagos time', 'Before: Sat, 9 Jan 2027, 18:00 to 22:00 London time'],
    ],
    ['the place', ['place'], {}, { place: LAGOS }, 'has moved', ['New place: The Shrine, Lagos, Nigeria', 'Before: Leeds, United Kingdom']],
    ['a place without a venue', ['place'], { place: LAGOS }, {}, 'has moved', ['New place: Leeds, United Kingdom', 'Before: The Shrine, Lagos, Nigeria']],
    ['a place to online', ['place'], { place: LAGOS }, { place: ONLINE }, 'has moved', ['New place: Online', 'Before: The Shrine, Lagos, Nigeria']],
    ['online to a place', ['place'], { place: ONLINE }, { place: LAGOS }, 'has moved', ['New place: The Shrine, Lagos, Nigeria', 'Before: Online']],
    ['only the street', ['place'], { place: LAGOS }, { place: LAGOS }, 'has changed', ['The address has changed.']],
    ['only the web address', ['place'], { place: ONLINE }, { place: ONLINE }, 'has changed', ['The link to join has changed.']],
    [
        'everything, what decides whether to come first',
        ['title', 'time', 'place'],
        { title: 'Afrobeat Night' },
        // 19:00 in Lagos.
        { start_at: '2027-01-09T18:00:00Z', end_at: '2027-01-09T22:00:00Z', timezone: 'Africa/Lagos', place: LAGOS },
        'has changed',
        ['New time: Sat, 9 Jan 2027, 19:00 to 23:00 local time', 'Before: Sat, 9 Jan 2027, 18:00 to 22:00 local time', 'New place: The Shrine, Lagos, Nigeria', 'Before: Leeds, United Kingdom', 'It was called Afrobeat Night.'],
    ],
];

const invite: PeopleNews = {
    id: 5,
    kind: 'quiz_invite',
    created_at: '2026-12-26T12:00:00Z',
    is_read: true,
    actor: member(),
    event: null,
    quiz_title: 'Highlife legends',
    invite_state: 'open',
    game_code: 'K7MPQ4',
};

async function open(...items: NotificationItem[]) {
    vi.mocked(djangoGet).mockResolvedValue(ok(listOf(items)));
    render(await NotificationsPage({ searchParams: Promise.resolve({}) }));

    return screen.getAllByRole('listitem');
}

const linesOf = (row: HTMLElement) => [...row.querySelectorAll('.notification__detail')].map((line) => line.textContent);

beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(markReadAction).mockResolvedValue({ ok: true });
});

describe('news about events', () => {
    it.each(CASES)('says what is new: %s', async (_name, changed, before, after, heading, lines) => {
        const [row] = await open(changedEvent(1, changed, before, after));

        // The whole row, so that nothing more is said, such as who did it.
        expect(row!.querySelector('.notification__text')).toHaveTextContent(new RegExp(`^Afrobeats Night ${heading}$`));
        expect(linesOf(row!)).toEqual(lines);
        expect(row).toHaveTextContent(`Afrobeats Night ${heading}${lines.join('')}26 DecemberSee event Afrobeats Night`);
    });

    it('links to the event, with a quiet button and a picture on its topic', async () => {
        const [row] = await open(changedEvent(1, ['time'], {}, LATER));
        const links = within(row!).getAllByRole('link');

        expect(links.map((link) => link.textContent)).toEqual(['Afrobeats Night', 'See event Afrobeats Night']);
        expect(links.map((link) => link.getAttribute('href'))).toEqual(['/events/12', '/events/12']);
        expect(links[1]).toHaveClass('btn btn-line', { exact: true });
        expect(row!.firstElementChild).toHaveAttribute('aria-hidden', 'true');
        expect(row!.firstElementChild).toHaveClass('topic-music');
    });

    it('says that a removed event is gone, without a link or a button', async () => {
        const [row] = await open(removedEvent(1));

        expect(row).toHaveTextContent(/^Jollof workshop is not on AfroUrban any moreIt was planned for Sun, 17 Jan 2027\.26 December$/);
        expect(within(row!).queryByRole('link')).toBeNull();
        expect(within(row!).queryByRole('button')).toBeNull();
        expect(row!.firstElementChild).toHaveClass('topic-none');
    });

    it('crosses out the calendar of a removed event only, as a changed one can also have no topic', async () => {
        const changed = changedEvent(2, ['time'], {}, LATER);
        const rows = await open({ ...changed, event: { ...changed.event, category: 'education_workshop' } }, removedEvent(1));
        const icons = rows.map((row) => row.querySelector('svg')!.getAttribute('class'));

        expect(rows[0]!.firstElementChild).toHaveClass('topic-none');
        expect(icons[0]).not.toContain('calendar-off');
        expect(icons[1]).toContain('calendar-off');
    });

    it('marks what it was before, so that it stands back', async () => {
        const [row] = await open(changedEvent(1, ['time'], {}, LATER));

        expect([...row!.querySelectorAll('.notification__detail--old')].map((line) => line.textContent)).toEqual(['Before: Sat, 9 Jan 2027, 18:00 to 22:00 local time']);
    });

    it('stands between news about people, which keeps the one gold button', async () => {
        const rows = await open(changedEvent(7, ['time'], {}, LATER, false), removedEvent(6), invite);

        expect(rows.map((row) => row.classList.contains('notification--unread'))).toEqual([true, false, false]);
        expect(rows[0]).toHaveTextContent('Unread,');
        expect(rows[2]).toHaveTextContent('Amara Okafor invites you to play Highlife legends');
        expect(screen.getAllByRole('link').filter((link) => link.className === 'btn')).toEqual([
            screen.getByRole('link', { name: 'Go to the game of Amara Okafor' }),
        ]);
        await waitFor(() => expect(markReadAction).toHaveBeenCalledExactlyOnceWith(7));
    });

    it('sets a title in one font when the headline font lacks a letter', async () => {
        const [row] = await open(changedEvent(1, ['time'], {}, { ...LATER, title: 'Ọjọ́ Ṣàngó' }));

        expect(within(row!).getByRole('link', { name: 'Ọjọ́ Ṣàngó' })).toHaveClass('is-text-font');
    });
});

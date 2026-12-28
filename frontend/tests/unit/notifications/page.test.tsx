import { act, render, screen, waitFor, within } from '@testing-library/react';
import { renderToString } from 'react-dom/server';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { acceptAction, followAction } from '@/app/members/actions';
import type { NotificationItem, PeopleNews } from '@/app/notifications/_lib/schemas';
import { timeAgo } from '@/app/notifications/_lib/time-ago';
import { markReadAction } from '@/app/notifications/actions';
import NotificationsPage from '@/app/notifications/page';
import { djangoGet } from '@/lib/api/django-client';
import { NOTIFICATIONS_READ_EVENT } from '@/lib/notifications-read';

import { failed, listOf, member, ok } from '../members/fixtures';

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn() }));
vi.mock('@/app/notifications/actions', () => ({ markReadAction: vi.fn() }));
vi.mock('@/app/members/actions', () => ({ acceptAction: vi.fn(), declineAction: vi.fn(), followAction: vi.fn(), unfollowAction: vi.fn() }));

function item(id: number, kind: PeopleNews['kind'], changes: Partial<PeopleNews> = {}): PeopleNews {
    return {
        id,
        kind,
        created_at: '2026-12-26T12:00:00Z',
        is_read: true,
        actor: member(),
        event: null,
        quiz_title: null,
        invite_state: null,
        game_code: null,
        ...changes,
    };
}

const invite = (id: number, changes: Partial<PeopleNews>) => item(id, 'quiz_invite', { quiz_title: 'Highlife legends', ...changes });
const page = (query: { page?: string } = {}) => NotificationsPage({ searchParams: Promise.resolve(query) });
const answer = (...items: NotificationItem[]) => vi.mocked(djangoGet).mockResolvedValue(ok(listOf(items)));
const rows = () => screen.getAllByRole('listitem');

beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(markReadAction).mockResolvedValue({ ok: true });
});

describe('/notifications', () => {
    it('says what happened, with the action that fits', async () => {
        answer(
            invite(6, { invite_state: 'open', game_code: 'K7MPQ4' }),
            invite(5, { invite_state: 'started' }),
            invite(4, { invite_state: 'over' }),
            item(3, 'follow_request', { actor: member({ username: 'kwame', name: 'Kwame' }) }),
            item(2, 'request_accepted'),
            item(1, 'new_follower'),
        );
        render(await page());
        const [open, started, over, request, accepted, follower] = rows();

        expect(open).toHaveTextContent('Amara Okafor invites you to play Highlife legends');
        expect(within(open!).getByRole('link', { name: 'Go to the game of Amara Okafor' })).toHaveAttribute('href', '/quizzes/games/K7MPQ4');
        expect(started).toHaveTextContent('This game has started');
        expect(over).toHaveTextContent('This game is over');
        expect(within(over!).queryByRole('link', { name: /game/ })).toBeNull();
        expect(request).toHaveTextContent('Kwame asks to follow you');
        expect(within(request!).getAllByRole('button').map((button) => button.textContent)).toEqual(['Accept Kwame', 'Decline Kwame']);
        expect(accepted).toHaveTextContent('Amara Okafor accepted your request');
        expect(within(accepted!).getByRole('link', { name: 'See profile of Amara Okafor' })).toHaveAttribute('href', '/members/amara');
        expect(follower).toHaveTextContent('Amara Okafor follows you');
        expect(within(follower!).getByRole('button', { name: 'Follow back Amara Okafor' })).toBeInTheDocument();
        // Everything was read before, so there is nothing to mark.
        expect(screen.queryByText(/Unread/)).toBeNull();
        expect(markReadAction).not.toHaveBeenCalled();
    });

    it('has one gold button, for the newest game that can be joined, and a bar on what is new', async () => {
        answer(
            invite(4, { invite_state: 'over', is_read: false }),
            invite(3, { invite_state: 'open', game_code: 'K7MPQ4', created_at: new Date(Date.now() - 5 * 60_000).toISOString() }),
            invite(2, { invite_state: 'open', game_code: 'P7MPQ4' }),
        );
        render(await page());

        expect(screen.getAllByRole('link', { name: /^Go to the game/ }).map((link) => link.className)).toEqual(['btn', 'btn btn-line']);
        expect(rows().map((row) => row.classList.contains('notification--unread'))).toEqual([true, false, false]);
        expect(rows()[1]).toHaveTextContent('5 minutes ago');
    });

    it.each([
        ['2026-12-26T11:59:30Z', 'Just now'],
        ['2026-12-26T12:00:10Z', 'Just now'],
        ['2026-12-26T11:59:00Z', '1 minute ago'],
        ['2026-12-26T11:00:01Z', '59 minutes ago'],
        ['2026-12-26T10:59:00Z', '1 hour ago'],
        ['2026-12-25T12:00:01Z', '23 hours ago'],
        ['2026-12-25T12:00:00Z', '25 December'],
    ])('says when %s was', (createdAt, words) => {
        expect(timeAgo(createdAt, Date.parse('2026-12-26T12:00:00Z'))).toBe(words);
    });

    it('marks nothing while the server draws the page', async () => {
        answer(item(7, 'new_follower', { is_read: false }));
        const html = renderToString(await page());

        expect(html).toContain('Unread');
        expect(markReadAction).not.toHaveBeenCalled();
        expect(vi.mocked(djangoGet).mock.calls).toEqual([['/notifications/?page=1', expect.anything()]]);
    });

    it('marks the newest and older ones once it is shown, then tells the bell', async () => {
        const heard = vi.fn();
        window.addEventListener(NOTIFICATIONS_READ_EVENT, heard);
        answer(item(9, 'new_follower', { is_read: false }), item(7, 'request_accepted', { is_read: false }));
        const { rerender } = render(await page());

        await waitFor(() => expect(heard).toHaveBeenCalledTimes(1));
        expect(markReadAction).toHaveBeenCalledExactlyOnceWith(9);
        expect(screen.getAllByText('Unread,')).toHaveLength(2);

        // Loaded again on the same visit: they are read now, but the words stay.
        answer(item(9, 'new_follower'), item(7, 'request_accepted'));
        rerender(await page());
        expect(screen.getAllByText('Unread,')).toHaveLength(2);
        window.removeEventListener(NOTIFICATIONS_READ_EVENT, heard);
    });

    it('does not tell the bell when marking failed', async () => {
        const heard = vi.fn();
        window.addEventListener(NOTIFICATIONS_READ_EVENT, heard);
        vi.mocked(markReadAction).mockRejectedValue(new Error('offline'));
        answer(item(9, 'new_follower', { is_read: false }));
        render(await page());
        await act(async () => undefined);
        expect(heard).not.toHaveBeenCalled();
        window.removeEventListener(NOTIFICATIONS_READ_EVENT, heard);
    });

    it('accepts a request, and keeps the message and the focus when it was the last one', async () => {
        vi.mocked(acceptAction).mockResolvedValue({ ok: true });
        answer(item(3, 'follow_request'));
        const { rerender } = render(await page());

        await userEvent.click(screen.getByRole('button', { name: 'Accept Amara Okafor' }));
        answer();
        rerender(await page());

        expect(acceptAction).toHaveBeenCalledWith('amara');
        expect(screen.getByRole('status')).toHaveTextContent('Amara Okafor follows you now.');
        expect(screen.getByText('You have no notifications.')).toBeInTheDocument();
        expect(screen.getByRole('region', { name: 'Your notifications' })).toHaveFocus();
    });

    it('follows back', async () => {
        vi.mocked(followAction).mockResolvedValue({ ok: true, followState: 'following' });
        answer(item(1, 'new_follower'));
        render(await page());

        await userEvent.click(screen.getByRole('button', { name: 'Follow back Amara Okafor' }));
        expect(await screen.findByRole('button', { name: /^Following Amara Okafor/ })).toHaveFocus();
    });

    it('has pages, and leads back from an empty one', async () => {
        vi.mocked(djangoGet).mockResolvedValue(ok({ ...listOf([item(1, 'new_follower')], 41), next: 'x', previous: 'y' }));
        const { unmount } = render(await page({ page: '2' }));
        expect(djangoGet).toHaveBeenCalledWith('/notifications/?page=2', expect.anything());
        expect(screen.getByRole('link', { name: 'Next' })).toHaveAttribute('href', '/notifications?page=3');
        unmount();

        answer();
        render(await page({ page: '9' }));
        expect(screen.getByRole('link', { name: 'Back to the first page' })).toHaveAttribute('href', '/notifications');
    });

    it('says what went wrong', async () => {
        vi.mocked(djangoGet).mockResolvedValue(failed(503, undefined, 'The service is unavailable.'));
        render(await page());
        expect(screen.getByRole('alert')).toHaveTextContent('The service is unavailable.');
    });
});

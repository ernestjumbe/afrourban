import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { followAction } from '@/app/members/actions';
import { GameLobby } from '@/app/quizzes/games/_components/GameLobby';
import { GameResults } from '@/app/quizzes/games/_components/GameResults';
import type { LoadInTurn } from '@/app/quizzes/games/_lib/action-result';
import type { Invitee } from '@/app/quizzes/games/_lib/invitees';
import type { GameState } from '@/app/quizzes/games/_lib/schemas';
import { inviteFollowerAction, loadInviteesAction } from '@/app/quizzes/games/actions';

import { finishedState, finishedWithMembers, gamePlayer, hostLobbyState, lobbyState } from './game-fixtures';

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn(), push: vi.fn() }) }));
vi.mock('@/app/members/actions', () => ({ followAction: vi.fn(), unfollowAction: vi.fn() }));
vi.mock('@/app/quizzes/games/actions', () => ({
    inviteFollowerAction: vi.fn(),
    leaveGameAction: vi.fn(),
    loadInviteesAction: vi.fn(),
    removePlayerAction: vi.fn(),
    reportNameAction: vi.fn(),
    startGameAction: vi.fn(),
}));

const run = vi.fn();
const calls = vi.fn();
/** The queue: counts what goes through it. */
const load: LoadInTurn = (request) => {
    calls();

    return request();
};
const invitee = (username: string, changes: Partial<Invitee> = {}): Invitee => ({ username, name: username, avatar: null, avatar_small: null, invite_state: 'can_invite', ...changes });
const found = (people: Invitee[], hasMore = false) => vi.mocked(loadInviteesAction).mockResolvedValueOnce({ ok: true, people, hasMore });

beforeEach(() => {
    vi.resetAllMocks();
});

describe('inviting followers', () => {
    const lobby = (state: GameState = hostLobbyState) => render(<GameLobby state={state} topic="topic-music" run={run} load={load} />);
    const open = () => userEvent.click(screen.getByText('Invite followers'));

    it('is only for the host, and not when the game is full', () => {
        const { unmount } = lobby(lobbyState);
        expect(screen.queryByText('Invite followers')).toBeNull();
        unmount();

        lobby({ ...hostLobbyState, players: [1, 2, 3, 4, 5, 6].map((id) => gamePlayer(id, `Name ${id}`)) });
        expect(screen.queryByText('Invite followers')).toBeNull();
    });

    it('comes after the start button, which says who is here', () => {
        lobby({ ...hostLobbyState, players: [...hostLobbyState.players.slice(0, 1), gamePlayer(8, 'Zainab'), gamePlayer(9, 'Thabo')] });
        const start = screen.getByRole('button', { name: 'Start the quiz' });

        expect(start.compareDocumentPosition(screen.getByText('Invite followers'))).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
        expect(screen.getByText('In the game with you: Zainab and Thabo.')).toBeInTheDocument();
    });

    it('asks for nothing until it is opened, then lists who can be invited', async () => {
        found([invitee('amara'), invitee('kwame', { invite_state: 'invited' }), invitee('zainab', { invite_state: 'in_game' })]);
        lobby();
        expect(loadInviteesAction).not.toHaveBeenCalled();
        await open();

        const rows = within(await screen.findByRole('list', { name: 'Followers' })).getAllByRole('listitem');
        expect(loadInviteesAction).toHaveBeenCalledExactlyOnceWith('K7MPQ4', '', 1);
        expect(within(rows[0]!).getByRole('button', { name: 'Invite amara' })).toBeInTheDocument();
        expect(rows[1]).toHaveTextContent('Invited');
        expect(rows[2]).toHaveTextContent('In the game');
        expect(screen.getByText(/You can invite people who follow you\. They see your invite on AfroUrban\. Send the link too/)).toBeInTheDocument();
        expect(within(rows[0]!).queryByRole('link')).toBeNull();
    });

    it('invites through the queue, then puts the focus on the result', async () => {
        found([invitee('amara')]);
        vi.mocked(inviteFollowerAction).mockResolvedValue({ ok: true, state: 'invited' });
        lobby();
        await open();
        await userEvent.click(await screen.findByRole('button', { name: 'Invite amara' }));

        expect(inviteFollowerAction).toHaveBeenCalledExactlyOnceWith('K7MPQ4', 'amara');
        expect(await screen.findByText('Invited')).toHaveFocus();
        expect(calls).toHaveBeenCalledTimes(2);
    });

    it('shows the reason when Django refuses', async () => {
        found([invitee('amara')]);
        vi.mocked(inviteFollowerAction).mockResolvedValue({ ok: false, message: 'You can invite at most 20 people to a game.' });
        lobby();
        await open();
        await userEvent.click(await screen.findByRole('button', { name: 'Invite amara' }));

        expect(await screen.findByRole('alert')).toHaveTextContent('You can invite at most 20 people to a game.');
        expect(screen.getByRole('button', { name: 'Invite amara' })).toBeInTheDocument();
    });

    it('searches when the form is sent, not on each key', async () => {
        found([invitee('amara'), invitee('kwame')]);
        lobby();
        await open();
        await screen.findByRole('list', { name: 'Followers' });
        await userEvent.type(screen.getByRole('searchbox', { name: 'Name or username' }), 'zz');
        expect(loadInviteesAction).toHaveBeenCalledTimes(1);

        found([]);
        await userEvent.click(screen.getByRole('button', { name: 'Search' }));
        expect(loadInviteesAction).toHaveBeenLastCalledWith('K7MPQ4', 'zz', 1);
        expect(await screen.findByText('No follower matches “zz”.')).toBeInTheDocument();
        expect(screen.getByRole('searchbox', { name: 'Name or username' })).toBeInTheDocument();
    });

    it('adds the next page, each person once', async () => {
        found([invitee('amara'), invitee('kwame')], true);
        lobby();
        await open();
        found([invitee('kwame'), invitee('zainab')]);
        await userEvent.click(await screen.findByRole('button', { name: 'Show more' }));

        const list = screen.getByRole('list', { name: 'Followers' });
        expect(await within(list).findByRole('button', { name: 'Invite zainab' })).toBeInTheDocument();
        expect(within(list).getAllByRole('listitem')).toHaveLength(3);
        expect(screen.queryByRole('button', { name: 'Show more' })).toBeNull();
        expect(list).toHaveFocus();
    });

    it('points to the link when nobody follows the host', async () => {
        found([]);
        lobby();
        await open();
        expect(await screen.findByText(/Nobody follows you yet.*Send the link or the code instead\./)).toBeInTheDocument();
        expect(screen.queryByRole('searchbox')).toBeNull();
    });
});

describe('following after a game', () => {
    const results = (state: GameState, review: React.ReactNode = <p>My answers</p>) =>
        render(<GameResults state={state} topic="topic-music" run={run} load={load} hasJustEnded={false} review={review} story={null} />);
    const heading = () => screen.queryByRole('heading', { name: 'Follow the people you played with' });

    it('lists the others who have a page, through the queue, and leaves the ranking alone', async () => {
        vi.mocked(followAction).mockResolvedValue({ ok: true, followState: 'following' });
        results(finishedWithMembers);
        const section = within(screen.getByRole('region', { name: 'Follow the people you played with' }));

        expect(section.getAllByRole('link').map((link) => link.getAttribute('href'))).toEqual(['/members/amina', '/members/sara']);
        expect(section.getByRole('button', { name: 'Ask to follow Sara' })).toBeInTheDocument();
        expect(within(screen.getByRole('list', { name: 'Ranking' })).queryAllByRole('button')).toEqual([]);

        await userEvent.click(section.getByRole('button', { name: 'Follow Amina' }));
        expect(await section.findByRole('button', { name: /^Following Amina/ })).toBeInTheDocument();
        expect(calls).toHaveBeenCalledTimes(1);
    });

    it('waits for the reviewed answers', () => {
        results(finishedWithMembers, null);
        expect(heading()).toBeNull();
    });

    it.each([
        ['an older API', finishedState.results],
        ['nobody with a page', finishedWithMembers.results!.map((result) => ({ ...result, member: null }))],
        [
            'only people they follow',
            finishedWithMembers.results!.map((result) => ({ ...result, member: result.member && { ...result.member, follow_state: 'following' as const } })),
        ],
    ])('is not there with %s', (_name, rows) => {
        results({ ...finishedState, results: rows });
        expect(heading()).toBeNull();
    });
});

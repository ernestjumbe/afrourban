import { act, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import AttemptPage from '@/app/quizzes/attempts/[attemptId]/page';
import GamePage, { metadata } from '@/app/quizzes/games/[code]/page';
import { GameLobby } from '@/app/quizzes/games/_components/GameLobby';
import { GamePlay } from '@/app/quizzes/games/_components/GamePlay';
import { GameResults } from '@/app/quizzes/games/_components/GameResults';
import { GameRoom } from '@/app/quizzes/games/_components/GameRoom';
import { JoinGame } from '@/app/quizzes/games/_components/JoinGame';
import type { GameActionResult, LoadInTurn } from '@/app/quizzes/games/_lib/action-result';
import type { GameState } from '@/app/quizzes/games/_lib/schemas';
import { answerGameAction, leaveGameAction, removePlayerAction, reportNameAction, startGameAction } from '@/app/quizzes/games/actions';
import JoinPage from '@/app/quizzes/join/page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';

import { addDialogMethods, questionImage } from './dialog';
import {
    answeredState,
    closedState,
    countdownState,
    finishedState,
    gamePlayer,
    gamePreview,
    hostLobbyState,
    lobbyState,
    questionState,
} from './game-fixtures';

const router = { refresh: vi.fn(), push: vi.fn() };
vi.mock('next/navigation', () => ({
    useRouter: () => router,
    redirect: (url: string) => {
        throw new Error(`redirect:${url}`);
    },
    notFound: () => {
        throw new Error('not found');
    },
}));
vi.mock('@/app/quizzes/games/actions', () => ({
    answerGameAction: vi.fn(),
    createGameAction: vi.fn(),
    inviteFollowerAction: vi.fn(),
    joinGameAction: vi.fn(),
    leaveGameAction: vi.fn(),
    loadInviteesAction: vi.fn(),
    openGameAction: vi.fn(),
    removePlayerAction: vi.fn(),
    reportNameAction: vi.fn(),
    startGameAction: vi.fn(),
}));
vi.mock('@/app/members/actions', () => ({ followAction: vi.fn(), unfollowAction: vi.fn() }));
vi.mock('@/app/quizzes/actions', () => ({ startQuizAction: vi.fn(), nextQuestionAction: vi.fn(), answerQuestionAction: vi.fn(), bookmarkQuizAction: vi.fn(), removeQuizBookmarkAction: vi.fn() }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn(), djangoSend: vi.fn() }));
vi.mock('@/lib/api/access-token', () => ({ readAccessToken: vi.fn() }));

const run = vi.fn((action: () => Promise<GameActionResult>) => action());
const load: LoadInTurn = (request) => request();
const settle = () => act(async () => undefined);
const ok = (data: unknown) => ({ ok: true as const, status: 200, data });
const fail = (status: number) => ({ ok: false as const, status, fieldErrors: {}, message: 'No.' });

beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(readAccessToken).mockResolvedValue('token');
    Element.prototype.scrollTo = vi.fn();
    window.scrollTo = vi.fn();
});

afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
});

describe('joining', () => {
    it('shows the quiz, the host, the name to be used and what others see', () => {
        render(<JoinGame game={gamePreview} />);
        expect(screen.getByRole('heading', { name: 'Highlife legends' })).toBeInTheDocument();
        expect(screen.getByText('Amina invites you to play. It has 3 questions. 3 players are here, and there is room for 3 more.')).toBeInTheDocument();
        expect(screen.getByText(/You play as Leo\. Everyone in this game sees your name and score/)).toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Join' })).toBeInTheDocument();
    });

    it('says how someone without a name will be shown', () => {
        render(<JoinGame game={{ ...gamePreview, my_name: null }} />);
        expect(screen.getByText(/You will be shown as Player and a number\./)).toBeInTheDocument();
    });

    it.each([
        ['full', { can_join: false }, /This game is full\. It has room for 6 players/],
        ['started', { can_join: false, status: 'playing' as const }, /This game has started/],
        ['finished', { can_join: false, status: 'finished' as const }, /This game is over/],
        ['closed', { can_join: false, status: 'closed' as const }, /This game is over/],
        ['left during play', { can_join: false, status: 'playing' as const, my_status: 'left' as const }, /You left this game/],
        ['removed', { can_join: false, my_status: 'removed' as const }, /The host took you out/],
    ])('explains why nobody can join: %s', (_name, changes, text) => {
        render(<JoinGame game={{ ...gamePreview, ...changes }} />);
        expect(screen.getByText(text)).toBeInTheDocument();
        expect(screen.queryByRole('button', { name: 'Join' })).not.toBeInTheDocument();
    });
});

describe('the lobby', () => {
    it('shows six places with host, you and away in words', () => {
        render(<GameLobby state={lobbyState} topic="topic-music" run={run} load={load} />);
        const seats = within(screen.getAllByRole('list')[0]!).getAllByRole('listitem');
        expect(seats.map((seat) => seat.textContent)).toEqual(['AminaHost', 'LeoYou', 'SaraAway', 'Free place', 'Free place', 'Free place']);
        expect(screen.getByText('K7MPQ4')).toBeInTheDocument();
        expect(screen.getByText('Waiting for the host to start.')).toBeInTheDocument();
        expect(screen.queryByText('Manage')).not.toBeInTheDocument();
    });

    it('stops inviting when it is full', () => {
        const players = [1, 2, 3, 4, 5, 6].map((id) => gamePlayer(id, `Name ${id}`));
        render(<GameLobby state={{ ...lobbyState, players }} topic="topic-music" run={run} load={load} />);
        expect(screen.getByText('The game is full.')).toBeInTheDocument();
        expect(screen.queryByRole('button', { name: 'Copy link' })).not.toBeInTheDocument();
    });

    it('lets the host start only with a second player, and says why', async () => {
        const alone: GameState = { ...hostLobbyState, players: [gamePlayer(1, 'Amina')] };
        const { rerender } = render(<GameLobby state={alone} topic="topic-music" run={run} load={load} />);
        expect(screen.getByRole('button', { name: 'Start the quiz' })).toBeDisabled();
        expect(screen.getByRole('button', { name: 'Start the quiz' })).toHaveAccessibleDescription(/at least one more player/);

        rerender(<GameLobby state={hostLobbyState} topic="topic-music" run={run} load={load} />);
        vi.mocked(startGameAction).mockResolvedValue({ ok: false, message: 'This quiz cannot be played now.' });
        fireEvent.click(screen.getByRole('button', { name: 'Start the quiz' }));
        expect(await screen.findByRole('alert')).toHaveTextContent('This quiz cannot be played now.');
    });

    it('keeps removing and reporting behind one button, and thanks for a report', async () => {
        vi.mocked(removePlayerAction).mockResolvedValue({ ok: true, state: hostLobbyState });
        vi.mocked(reportNameAction).mockResolvedValue({ ok: true, state: null });
        render(<GameLobby state={hostLobbyState} topic="topic-music" run={run} load={load} />);
        expect(screen.queryByRole('button', { name: /Remove|Report/ })).not.toBeInTheDocument();
        fireEvent.click(screen.getByRole('button', { name: 'Manage Player 3' }));
        // Player 3 has no name of their own to report.
        expect(screen.queryByRole('button', { name: /Report/ })).not.toBeInTheDocument();
        fireEvent.click(screen.getByRole('button', { name: 'Close Player 3' }));
        fireEvent.click(screen.getByRole('button', { name: 'Manage Leo' }));
        expect(screen.getByText(/cannot join this game again/)).toBeInTheDocument();
        fireEvent.click(screen.getByRole('button', { name: 'Remove from the game Leo' }));
        await settle();
        expect(removePlayerAction).toHaveBeenCalledWith('K7MPQ4', 2);
        fireEvent.click(screen.getByRole('button', { name: 'Report name Leo' }));
        await settle();
        expect(reportNameAction).toHaveBeenCalledWith('K7MPQ4', 2);
        expect(screen.getByText('Thank you. We will look at this name.')).toBeInTheDocument();
    });

    it('copies the link, and shows it when the browser refuses', async () => {
        const writeText = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('denied'));
        vi.stubGlobal('navigator', { clipboard: { writeText } });
        render(<GameLobby state={hostLobbyState} topic="topic-music" run={run} load={load} />);
        expect(screen.queryByRole('button', { name: 'Share link' })).not.toBeInTheDocument();
        fireEvent.click(screen.getByRole('button', { name: 'Copy link' }));
        expect(await screen.findByText('Link copied.')).toBeInTheDocument();
        expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/quizzes/games/K7MPQ4`);
        fireEvent.click(screen.getByRole('button', { name: 'Copy link' }));
        expect(await screen.findByText(/The link is http.*K7MPQ4/)).toBeInTheDocument();
    });

    it('offers to share the link where the browser can', () => {
        const share = vi.fn().mockRejectedValue(new DOMException('closed', 'AbortError'));
        vi.stubGlobal('navigator', { share });
        render(<GameLobby state={lobbyState} topic="topic-music" run={run} load={load} />);
        fireEvent.click(screen.getByRole('button', { name: 'Share link' }));
        expect(share).toHaveBeenCalledWith(expect.objectContaining({ url: expect.stringContaining('/quizzes/games/K7MPQ4') }));
    });

    it('leaves after asking, and goes to the quiz', async () => {
        vi.mocked(leaveGameAction).mockResolvedValue({ ok: true, state: null });
        render(<GameLobby state={lobbyState} topic="topic-music" run={run} load={load} />);
        fireEvent.click(screen.getByRole('button', { name: 'Yes, leave the game', hidden: true }));
        await settle();
        expect(run).toHaveBeenCalledWith(expect.any(Function), { isLast: true });
        expect(router.push).toHaveBeenCalledWith('/quizzes/4');
    });
});

describe('playing', () => {
    const play = (state: GameState, endsAt: number | null = null) => <GamePlay state={state} endsAt={endsAt} topic="topic-music" run={run} />;

    it('counts down to the next question', async () => {
        vi.useFakeTimers();
        render(play(countdownState, Date.now() + 4000));
        expect(screen.getByRole('heading', { name: 'Next question in 4 seconds' })).toBeInTheDocument();
        await act(() => vi.advanceTimersByTimeAsync(3000));
        expect(screen.getByRole('heading', { name: 'Next question in 1 second' })).toBeInTheDocument();
        await act(() => vi.advanceTimersByTimeAsync(1000));
        expect(screen.getByRole('heading', { name: 'Next question is coming' })).toBeInTheDocument();
    });

    it('focuses the question when it opens, and not when others answer', () => {
        const { rerender } = render(play(countdownState));
        rerender(play(questionState));
        expect(screen.getByRole('heading', { name: 'Who recorded “Sweet Mother”?' })).toHaveFocus();
        screen.getByRole('button', { name: 'Picture 2' }).focus();
        rerender(play({ ...questionState, players: questionState.players.map((player) => ({ ...player, has_answered: player.id === 1 })) }));
        expect(screen.getByRole('button', { name: 'Picture 2' })).toHaveFocus();
        expect(screen.getByText('1 of 2 others have answered. 1 is away.')).toBeInTheDocument();
    });

    it('keeps the larger image open when others answer, and closes it for the next question', () => {
        addDialogMethods();
        const withImage = (id: number): GameState => ({ ...questionState, question: { ...questionState.question!, ...questionImage, id } });
        const { rerender } = render(play(withImage(51)));
        fireEvent.click(screen.getByRole('button', { name: /Enlarge image/ }));
        rerender(play({ ...withImage(51), players: questionState.players.map((player) => ({ ...player, has_answered: true })) }));
        expect(screen.getByRole('dialog')).toHaveTextContent('20 seconds left');

        rerender(play(withImage(52)));
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
        expect(screen.getByRole('img', { name: 'A tower beside a river' })).toBeInTheDocument();

        rerender(play(countdownState));
        expect(screen.queryByRole('img', { name: 'A tower beside a river' })).not.toBeInTheDocument();
    });

    it('sends one answer, then says who everyone is waiting for', async () => {
        vi.mocked(answerGameAction).mockResolvedValue({ ok: true, state: answeredState });
        const { rerender } = render(play(questionState));
        fireEvent.click(screen.getByRole('button', { name: 'Prince Nico Mbarga' }));
        fireEvent.click(screen.getByRole('button', { name: 'Picture 2' }));
        await settle();
        expect(answerGameAction).toHaveBeenCalledExactlyOnceWith('K7MPQ4', 51, 510);
        rerender(play(answeredState));
        // Sara is away, so nobody waits for her.
        expect(screen.getByRole('status')).toHaveTextContent('Your answer is in. Waiting for Amina.');
        expect(screen.getByRole('button', { name: 'Prince Nico Mbarga Your answer' })).toHaveAttribute('aria-pressed', 'true');
    });

    it('counts the players everyone waits for when there are many', () => {
        const players = [1, 2, 3, 4].map((id) => gamePlayer(id, `Name ${id}`, { has_answered: id === 2 }));
        render(play({ ...answeredState, players }));
        expect(screen.getByRole('status')).toHaveTextContent('Your answer is in. Waiting for 3 others.');
    });

    it('takes no answer after the time is up', async () => {
        vi.useFakeTimers();
        render(play(questionState, Date.now() + 1000));
        await act(() => vi.advanceTimersByTimeAsync(1500));
        expect(screen.getByRole('timer')).toHaveTextContent('Time is up');
        fireEvent.click(screen.getByRole('button', { name: 'Prince Nico Mbarga' }));
        expect(answerGameAction).not.toHaveBeenCalled();
    });

    it('shows a failed answer and lets the player try again', async () => {
        vi.mocked(answerGameAction).mockResolvedValue({ ok: false, message: 'We could not reach the site.' });
        render(play(questionState));
        fireEvent.click(screen.getByRole('button', { name: 'Prince Nico Mbarga' }));
        expect(await screen.findByRole('alert')).toHaveTextContent('We could not reach the site.');
        fireEvent.click(screen.getByRole('button', { name: 'Prince Nico Mbarga' }));
        await settle();
        expect(answerGameAction).toHaveBeenCalledTimes(2);
    });
});

describe('results', () => {
    const results = (state: GameState, hasJustEnded = false) => (
        <GameResults state={state} topic="topic-music" run={run} load={load} hasJustEnded={hasJustEnded} review={<p>My answers</p>} story={null} />
    );

    it('ranks everyone, marks the player and puts those who left last', () => {
        render(results(finishedState, true));
        expect(screen.getByRole('heading', { name: 'You came 2nd' })).toHaveFocus();
        const rows = within(screen.getByRole('list', { name: 'Ranking' })).getAllByRole('listitem');
        expect(rows.map((row) => row.textContent)).toEqual([
            '1stAmina3 of 3 rightin 12.4 seconds',
            '2ndLeo You1 of 3 rightin 30.0 seconds',
            '–SaraLeft the game',
        ]);
        expect(rows.map((row) => row.classList.contains('is-winner'))).toEqual([true, false, false]);
        expect(screen.queryByText('Report a name')).not.toBeInTheDocument();
    });

    it('names a shared place', () => {
        const shared = finishedState.results!.map((result) => (result.place ? { ...result, place: 1 } : result));
        render(results({ ...finishedState, results: shared }));
        expect(screen.getByRole('heading', { name: 'You share 1st place' })).toBeInTheDocument();
    });

    it('has no winner when nobody got one right', () => {
        const none = finishedState.results!.map((result) => (result.place ? { ...result, correct_count: 0 } : result));
        const { container } = render(results({ ...finishedState, results: none }));
        expect(screen.getByRole('heading', { name: 'Nobody got one right' })).toBeInTheDocument();
        expect(container.querySelector('.is-winner')).toBeNull();
    });

    it('lets the host report a name', () => {
        render(results({ ...finishedState, players: hostLobbyState.players, me: { ...finishedState.me, player_id: 1, is_host: true } }));
        expect(screen.getByRole('heading', { name: 'You won' })).toBeInTheDocument();
        expect(screen.getByText('Report a name')).toBeInTheDocument();
        expect(screen.getAllByRole('button', { name: /Report name/, hidden: true })).toHaveLength(1);
    });
});

describe('the room', () => {
    const answerWith = (state: GameState) =>
        vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, status: 200, type: 'basic', json: async () => state }));

    it('asks the server for the reviewed answers once the game has finished', async () => {
        answerWith(finishedState);
        const { rerender } = render(<GameRoom initial={questionState} review={null} />);
        await settle();
        expect(await screen.findByRole('heading', { name: 'You came 2nd' })).toHaveFocus();
        expect(router.refresh).toHaveBeenCalledTimes(1);
        rerender(<GameRoom initial={finishedState} review={<p>My answers</p>} />);
        expect(screen.getByText('My answers')).toBeInTheDocument();
        expect(router.refresh).toHaveBeenCalledTimes(1);
    });

    it('says why a game closed', async () => {
        answerWith(closedState);
        render(<GameRoom initial={lobbyState} review={null} />);
        expect(await screen.findByText('The host left, so this game is closed.')).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Back to the quiz' })).toHaveAttribute('href', '/quizzes/4');
    });

    it('says when it is reconnecting', async () => {
        vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')));
        render(<GameRoom initial={lobbyState} review={null} />);
        expect(await screen.findByText('Reconnecting…')).toBeInTheDocument();
        expect(screen.getByText('K7MPQ4')).toBeInTheDocument();
    });
});

describe('the pages', () => {
    const open = (code = 'k7mpq4') => GamePage({ params: Promise.resolve({ code }) });

    it('send signed-out visitors to the login and back, without naming the quiz', async () => {
        vi.mocked(readAccessToken).mockResolvedValue(null);
        render(await open());
        expect(screen.getByRole('link', { name: 'Log in to join' })).toHaveAttribute('href', '/login?callbackUrl=%2Fquizzes%2Fgames%2FK7MPQ4');
        expect(djangoGet).not.toHaveBeenCalled();
    });

    it('show the preview, and are not indexed', async () => {
        vi.mocked(djangoGet).mockResolvedValue(ok(gamePreview));
        render(await open());
        expect(screen.getByRole('button', { name: 'Join' })).toBeInTheDocument();
        expect(metadata.robots).toEqual({ index: false });
    });

    it('are not found for a bad or unknown code, and explain too many tries', async () => {
        await expect(open('nope')).rejects.toThrow('not found');
        vi.mocked(djangoGet).mockResolvedValueOnce(fail(404)).mockResolvedValueOnce(fail(429));
        await expect(open()).rejects.toThrow('not found');
        render(await open());
        expect(screen.getByRole('alert')).toHaveTextContent('No.');
    });

    it('send the attempt of a game to the game', async () => {
        const attempt = { id: 88, quiz: { id: 4, title: 'x' }, status: 'completed', total_questions: 3, game_code: 'K7MPQ4', questions: [] };
        vi.mocked(djangoGet).mockResolvedValue(ok(attempt));
        await expect(AttemptPage({ params: Promise.resolve({ attemptId: '88' }) })).rejects.toThrow('redirect:/quizzes/games/K7MPQ4');
    });

    it('have a field for the code', async () => {
        render(await JoinPage());
        expect(screen.getByRole('textbox', { name: 'Game code' })).toHaveAccessibleDescription(/Six letters and numbers/);
    });
});

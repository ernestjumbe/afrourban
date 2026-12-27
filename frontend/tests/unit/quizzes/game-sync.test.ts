import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

import type { GameActionResult } from '@/app/quizzes/games/_lib/action-result';
import type { GameState } from '@/app/quizzes/games/_lib/schemas';
import { useGameSync } from '@/app/quizzes/games/_lib/use-game-sync';

import { answeredState, countdownState, finishedState, lobbyState, questionState } from './game-fixtures';

const fetchMock = vi.fn();
const reload = vi.fn();
const json = (state: GameState) => ({ ok: true, status: 200, type: 'basic', json: async () => state });
const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal('fetch', fetchMock);
    vi.stubGlobal('location', { reload });
    fetchMock.mockReset().mockResolvedValue(json(lobbyState));
    reload.mockReset();
});

afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
});

it('syncs at once and then every two seconds in the lobby', async () => {
    renderHook(() => useGameSync(lobbyState));
    await wait(1);
    expect(fetchMock).toHaveBeenCalledExactlyOnceWith('/quizzes/games/K7MPQ4/sync', { method: 'POST', redirect: 'manual' });
    await wait(4001);
    expect(fetchMock).toHaveBeenCalledTimes(3);
});

it('syncs every 1.5 seconds during play, and once more when the countdown ends', async () => {
    fetchMock.mockResolvedValue(json({ ...countdownState, phase_ends_in_ms: 1000 }));
    const { result } = renderHook(() => useGameSync(countdownState));
    await wait(1);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    fetchMock.mockResolvedValue(json(questionState));
    await wait(1040);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    await wait(20);
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(result.current.state.phase).toBe('question');
    await wait(1500);
    expect(fetchMock).toHaveBeenCalledTimes(3);
});

it('keeps the earliest estimate of when a phase ends', async () => {
    const { result } = renderHook(() => useGameSync(questionState));
    const first = Date.now() + 20_000;
    // The next answers were slow: they say 20 seconds are left, but some have passed.
    fetchMock.mockResolvedValue(json(questionState));
    await wait(1600);
    expect(result.current.endsAt).toBe(first);
});

it('stops when the game is over', async () => {
    fetchMock.mockResolvedValue(json(finishedState));
    const { result } = renderHook(() => useGameSync(questionState));
    await wait(60_000);
    expect(result.current.state.phase).toBe('finished');
    expect(fetchMock).toHaveBeenCalledTimes(1);
});

it('stops when the page closes', async () => {
    const { unmount } = renderHook(() => useGameSync(lobbyState));
    await wait(1);
    unmount();
    await wait(60_000);
    expect(fetchMock).toHaveBeenCalledTimes(1);
});

it('sends an answer only after the sync in progress, and never two requests at once', async () => {
    let finishSync: (value: unknown) => void = () => undefined;
    fetchMock.mockReturnValueOnce(new Promise((resolve) => (finishSync = resolve)));
    const action = vi.fn(async (): Promise<GameActionResult> => ({ ok: true, state: answeredState }));
    const { result } = renderHook(() => useGameSync(questionState));
    await wait(1);

    const sent = result.current.run(action);
    await wait(5000);
    expect(action).not.toHaveBeenCalled();
    expect(fetchMock).toHaveBeenCalledTimes(1);

    finishSync(json(questionState));
    await wait(1);
    expect(action).toHaveBeenCalledTimes(1);
    expect(await sent).toMatchObject({ ok: true });
    expect(result.current.state.me.has_answered).toBe(true);
    expect(fetchMock).toHaveBeenCalledTimes(1);
});

it('syncs at once after a refused action, and reports a lost connection', async () => {
    const { result } = renderHook(() => useGameSync(questionState));
    await wait(1);
    const refused = result.current.run(async () => ({ ok: false, message: 'That question is not open.' }));
    await wait(1);
    expect(await refused).toMatchObject({ ok: false });
    expect(fetchMock).toHaveBeenCalledTimes(2);

    const broken = result.current.run(async () => {
        throw new Error('offline');
    });
    await wait(1);
    expect(await broken).toMatchObject({ ok: false, message: expect.stringContaining('connection') });
});

it('does not sync again after leaving', async () => {
    const { result } = renderHook(() => useGameSync(lobbyState));
    await wait(1);
    void result.current.run(async () => ({ ok: true, state: null }), { isLast: true });
    await wait(60_000);
    expect(fetchMock).toHaveBeenCalledTimes(1);
});

it('keeps the last state while offline and retries after 2, 4 and then every 8 seconds', async () => {
    const { result } = renderHook(() => useGameSync(questionState));
    fetchMock.mockRejectedValueOnce(new Error('offline')).mockResolvedValue({ ok: false, status: 503, type: 'basic' });
    await wait(1);
    expect(result.current.isReconnecting).toBe(true);
    expect(result.current.state.question?.id).toBe(51);

    for (const [delay, calls] of [
        [2000, 2],
        [4000, 3],
        [8000, 4],
        [8000, 5],
    ] as const) {
        await wait(delay - 2);
        expect(fetchMock).toHaveBeenCalledTimes(calls - 1);
        await wait(2);
        expect(fetchMock).toHaveBeenCalledTimes(calls);
    }

    fetchMock.mockResolvedValue(json(questionState));
    await wait(8000);
    expect(result.current.isReconnecting).toBe(false);
});

it.each([
    ['a login that ended', { ok: false, status: 401, type: 'basic' }],
    ['a redirect', { ok: false, status: 0, type: 'opaqueredirect' }],
    ['a player who was removed', { ok: false, status: 403, type: 'basic' }],
    ['a player who left in another tab', { ok: false, status: 409, type: 'basic' }],
])('loads the page again after %s', async (_name, response) => {
    fetchMock.mockResolvedValue(response);
    renderHook(() => useGameSync(lobbyState));
    await wait(60_000);
    expect(reload).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledTimes(1);
});

it('syncs at once when the tab becomes visible again', async () => {
    renderHook(() => useGameSync(lobbyState));
    await wait(500);
    document.dispatchEvent(new Event('visibilitychange'));
    await wait(1);
    expect(fetchMock).toHaveBeenCalledTimes(2);
});

it('never has a load and a sync open at once, and passes on what the load answers', async () => {
    const { result } = renderHook(() => useGameSync(lobbyState));
    await wait(1);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    let finish: (answer: { ok: true; people: string[] }) => void = () => undefined;
    const request = vi.fn(() => new Promise<{ ok: true; people: string[] }>((resolve) => (finish = resolve)));
    const answer = result.current.load(request);

    // Three syncs are due while the list is loading.
    await wait(7000);
    expect(request).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    finish({ ok: true, people: ['Amara'] });
    await expect(answer).resolves.toEqual({ ok: true, people: ['Amara'] });
    await wait(1);
    expect(fetchMock).toHaveBeenCalledTimes(2);
});

it('makes a load wait for an open sync, also when that is slow', async () => {
    let arrive: (value: unknown) => void = () => undefined;
    fetchMock.mockReturnValueOnce(new Promise((resolve) => (arrive = resolve)));
    const { result } = renderHook(() => useGameSync(lobbyState));
    await wait(1);

    const request = vi.fn(async () => ({ ok: true as const }));
    void result.current.load(request);
    await wait(3000);
    expect(request).not.toHaveBeenCalled();

    arrive(json(lobbyState));
    await wait(1);
    expect(request).toHaveBeenCalledTimes(1);
});

it('still loads one thing after another when the game is over, and says when it cannot', async () => {
    const { result } = renderHook(() => useGameSync(finishedState));
    const order: string[] = [];
    const slow = result.current.load(async () => {
        order.push('first starts');
        await new Promise((resolve) => setTimeout(resolve, 500));
        order.push('first ends');

        return { ok: true as const };
    });
    const failing = result.current.load<{ ok: true }>(async () => {
        order.push('second starts');
        throw new Error('offline');
    });
    await wait(600);
    await slow;
    expect(order).toEqual(['first starts', 'first ends', 'second starts']);
    await expect(failing).resolves.toEqual({ ok: false, message: 'We could not reach the site. Check your connection and try again.' });
    expect(fetchMock).not.toHaveBeenCalled();
});

import { beforeEach, describe, expect, it, vi } from 'vitest';

import { POST } from '@/app/quizzes/games/[code]/sync/route';
import { parseGameCode } from '@/app/quizzes/games/_lib/game-code';
import { answerTime, placeLabel } from '@/app/quizzes/games/_lib/ranking';
import {
    answerGameAction,
    createGameAction,
    inviteFollowerAction,
    joinGameAction,
    leaveGameAction,
    loadInviteesAction,
    openGameAction,
    removePlayerAction,
    reportNameAction,
} from '@/app/quizzes/games/actions';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet, djangoSend } from '@/lib/api/django-client';
import { publicMediaUrl } from '@/lib/api/media';
import { initialFormState } from '@/lib/forms/form-state';

import { gamePreview, lobbyState, questionState } from './game-fixtures';

vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn(), djangoSend: vi.fn() }));
vi.mock('@/lib/api/access-token', () => ({ readAccessToken: vi.fn() }));
vi.mock('@/lib/api/media', () => ({ publicMediaUrl: vi.fn((url: string | null) => url && `public:${url}`) }));
vi.mock('next/navigation', () => ({
    redirect: vi.fn((url: string) => {
        throw new Error(`redirect:${url}`);
    }),
}));

const ok = (data: unknown) => ({ ok: true as const, status: 200, data });
const fail = (status: number, code?: string) => ({ ok: false as const, status, fieldErrors: {}, message: 'No.', code });
const form = (values: Record<string, string>) => {
    const data = new FormData();
    Object.entries(values).forEach(([key, value]) => data.set(key, value));
    return data;
};

beforeEach(() => {
    vi.mocked(djangoGet).mockReset();
    vi.mocked(djangoSend).mockReset();
    vi.mocked(readAccessToken).mockResolvedValue('token');
});

it('reads codes in any case, with spaces and hyphens, and rejects letters that are never used', () => {
    expect(parseGameCode(' k7m-pq 4 ')).toBe('K7MPQ4');
    for (const bad of ['K7MPQ', 'K7MPQ44', 'K7MPQO', 'K7MPQ1', '../../x', '', null, undefined]) {
        expect(parseGameCode(bad)).toBeNull();
    }
});

it('writes places and times', () => {
    expect([1, 2, 3, 4, 6].map(placeLabel)).toEqual(['1st', '2nd', '3rd', '4th', '6th']);
    expect(answerTime(12_400)).toBe('12.4 seconds');
});

describe('form actions', () => {
    it('create a game and go to it', async () => {
        vi.mocked(djangoSend).mockResolvedValue(ok(lobbyState));
        await expect(createGameAction(initialFormState, form({ quiz_id: '4' }))).rejects.toThrow('redirect:/quizzes/games/K7MPQ4');
        expect(vi.mocked(djangoSend).mock.calls[0]?.slice(0, 2)).toEqual(['POST', '/quizzes/4/games/']);
    });

    it('open a typed code without joining', async () => {
        vi.mocked(djangoGet).mockResolvedValue(ok(gamePreview));
        await expect(openGameAction(initialFormState, form({ code: 'k7m pq4' }))).rejects.toThrow('redirect:/quizzes/games/K7MPQ4');
        expect(djangoSend).not.toHaveBeenCalled();
    });

    it('explain a wrong code and too many tries', async () => {
        expect(await openGameAction(initialFormState, form({ code: 'nope' }))).toMatchObject({ status: 'error', message: expect.stringContaining('six') });
        expect(djangoGet).not.toHaveBeenCalled();
        vi.mocked(djangoGet).mockResolvedValueOnce(fail(404)).mockResolvedValueOnce(fail(429));
        expect(await openGameAction(initialFormState, form({ code: 'K7MPQ4' }))).toMatchObject({ message: expect.stringContaining('No game has this code') });
        expect(await openGameAction(initialFormState, form({ code: 'K7MPQ4' }))).toMatchObject({ message: expect.stringContaining('Wait a minute') });
    });

    it('join, or show why not', async () => {
        vi.mocked(djangoSend).mockResolvedValueOnce(ok(lobbyState)).mockResolvedValueOnce(fail(409, 'game_full'));
        await expect(joinGameAction(initialFormState, form({ code: 'K7MPQ4' }))).rejects.toThrow('redirect:/quizzes/games/K7MPQ4');
        expect(await joinGameAction(initialFormState, form({ code: 'K7MPQ4' }))).toMatchObject({ status: 'error', message: 'No.' });
    });
});

describe('actions during a game', () => {
    it('send an answer and return the state with public picture addresses', async () => {
        vi.mocked(djangoSend).mockResolvedValue(ok(questionState));
        const result = await answerGameAction('K7MPQ4', 51, 510);
        expect(vi.mocked(djangoSend).mock.calls[0]?.slice(0, 3)).toEqual(['POST', '/quizzes/games/K7MPQ4/answers/', { question_id: 51, choice_id: 510 }]);
        expect(result.ok && result.state?.question?.choices[1]?.image_url).toBe('public:/media/e.t.png');
        expect(publicMediaUrl).toHaveBeenCalled();
    });

    it('treat leaving twice as left, and pass on other refusals', async () => {
        vi.mocked(djangoSend).mockResolvedValueOnce(fail(409, 'left_game')).mockResolvedValueOnce(fail(503));
        expect(await leaveGameAction('K7MPQ4')).toEqual({ ok: true, state: null });
        expect(await leaveGameAction('K7MPQ4')).toMatchObject({ ok: false });
    });

    it('never send a bad code or player to Django', async () => {
        expect(await leaveGameAction('../admin')).toMatchObject({ ok: false });
        expect(await removePlayerAction('K7MPQ4', -1)).toMatchObject({ ok: false });
        expect(await reportNameAction('K7MPQ4', Number.NaN)).toMatchObject({ ok: false });
        expect(djangoSend).not.toHaveBeenCalled();
    });
});

describe('the sync route', () => {
    const sync = (code = 'K7MPQ4') => POST(new Request('http://localhost/'), { params: Promise.resolve({ code }) });

    it('returns the state and is never stored', async () => {
        vi.mocked(djangoSend).mockResolvedValue(ok(questionState));
        const response = await sync('k7mpq4');
        expect(response.headers.get('Cache-Control')).toBe('no-store');
        expect((await response.json()).question.choices[1]).toMatchObject({ image_url: 'public:/media/e.t.png', image_small_url: 'public:/media/e.t-small.png' });
    });

    it('makes the image addresses of the question public too', async () => {
        const question = { ...questionState.question, image_url: '/media/q.webp', image_small_url: '/media/q-small.webp', image_description: 'A tower' };
        vi.mocked(djangoSend).mockResolvedValue(ok({ ...questionState, question }));
        expect((await (await sync()).json()).question).toMatchObject({
            image_url: 'public:/media/q.webp',
            image_small_url: 'public:/media/q-small.webp',
            image_description: 'A tower',
        });
    });

    it('answers 401 without a login, and passes on refusals', async () => {
        vi.mocked(readAccessToken).mockResolvedValueOnce(null);
        expect((await sync()).status).toBe(401);
        expect(djangoSend).not.toHaveBeenCalled();
        vi.mocked(djangoSend).mockResolvedValue(fail(403, 'removed_from_game'));
        const refused = await sync();
        expect([refused.status, await refused.json()]).toEqual([403, { code: 'removed_from_game' }]);
        expect((await sync('nope')).status).toBe(404);
    });
});

describe('inviting followers', () => {
    const invitee = { username: 'amara', name: 'Amara', avatar: null, avatar_small: null, invite_state: 'can_invite' };

    it('lists them a page at a time, with a search', async () => {
        vi.mocked(djangoGet).mockResolvedValue(ok({ next: 'x', results: [invitee] }));
        expect(await loadInviteesAction('k7mpq4', ' am & co ', 2)).toEqual({ ok: true, people: [invitee], hasMore: true });
        expect(vi.mocked(djangoGet).mock.calls[0]?.[0]).toBe('/quizzes/games/K7MPQ4/invitees/?search=am+%26+co&page=2&page_size=10');
    });

    it('sends one invite and passes on the reason for a refusal', async () => {
        vi.mocked(djangoSend).mockResolvedValueOnce(ok({ invite_state: 'invited' })).mockResolvedValueOnce(fail(409, 'too_many_invites')).mockResolvedValueOnce(fail(404));
        expect(await inviteFollowerAction('K7MPQ4', 'amara')).toEqual({ ok: true, state: 'invited' });
        expect(vi.mocked(djangoSend).mock.calls[0]?.slice(0, 3)).toEqual(['POST', '/quizzes/games/K7MPQ4/invites/', { username: 'amara' }]);
        expect(await inviteFollowerAction('K7MPQ4', 'amara')).toEqual({ ok: false, message: 'No.' });
        expect(await inviteFollowerAction('K7MPQ4', 'gone')).toEqual({ ok: false, message: 'This person cannot be invited any more.' });
    });

    it('asks Django nothing with a bad code', async () => {
        expect(await loadInviteesAction('../x', '', 1)).toMatchObject({ ok: false });
        expect(await inviteFollowerAction('../x', 'amara')).toMatchObject({ ok: false });
        expect(djangoGet).not.toHaveBeenCalled();
        expect(djangoSend).not.toHaveBeenCalled();
    });
});

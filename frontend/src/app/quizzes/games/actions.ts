'use server';

import { redirect } from 'next/navigation';

import { djangoGet, djangoSend, type ApiFailure } from '@/lib/api/django-client';
import { formError, type FormState } from '@/lib/forms/form-state';
import { parseId } from '@/lib/parse-id';

import type { GameActionResult, RequestFailure } from './_lib/action-result';
import { gamePath, parseGameCode } from './_lib/game-code';
import { InviteeListSchema, InviteResultSchema, type Invitee, type InviteState } from './_lib/invitees';
import { toPublicState } from './_lib/public-state';
import { GameStateSchema, GameViewSchema } from './_lib/schemas';

/** Server Actions of multiplayer games. Django owns the lobby, the clock and the scores. */

const QUIZ_NOT_FOUND = 'This quiz could not be found.';
const GAME_NOT_FOUND = 'No game has this code. Check it with the person who invited you.';
const TOO_MANY_TRIES = 'That was a lot of tries. Wait a minute, then try again.';

function lookupMessage(result: ApiFailure): string {
    if (result.status === 404) {
        return GAME_NOT_FOUND;
    }

    return result.status === 429 ? TOO_MANY_TRIES : result.message;
}

/** Open a lobby for a quiz and go to it. Django closes a lobby the player already had open. */
export async function createGameAction(_state: FormState, formData: FormData): Promise<FormState> {
    const quizId = parseId(formData.get('quiz_id'));

    if (!quizId) {
        return formError(QUIZ_NOT_FOUND);
    }

    const result = await djangoSend('POST', `/quizzes/${quizId}/games/`, null, GameStateSchema);

    if (!result.ok) {
        return formError(result.status === 404 ? QUIZ_NOT_FOUND : result.message);
    }

    redirect(gamePath(result.data.code));
}

/** Go to the game with the code someone typed. This does not join it. */
export async function openGameAction(_state: FormState, formData: FormData): Promise<FormState> {
    const code = parseGameCode(formData.get('code'));

    if (!code) {
        return formError('A code has six letters and numbers, such as K7MPQ4.');
    }

    const result = await djangoGet(`/quizzes/games/${code}/`, GameViewSchema);

    if (!result.ok) {
        return formError(lookupMessage(result));
    }

    redirect(gamePath(code));
}

/** Take a seat, then load the game's page again to show the lobby. */
export async function joinGameAction(_state: FormState, formData: FormData): Promise<FormState> {
    const code = parseGameCode(formData.get('code'));

    if (!code) {
        return formError(GAME_NOT_FOUND);
    }

    const result = await djangoSend('POST', `/quizzes/games/${code}/join/`, null, GameStateSchema);

    if (!result.ok) {
        return formError(lookupMessage(result));
    }

    redirect(gamePath(code));
}

async function sendToGame(codeInput: string, path: string, body: Record<string, unknown> | null = null): Promise<GameActionResult> {
    const code = parseGameCode(codeInput);

    if (!code) {
        return { ok: false, message: GAME_NOT_FOUND };
    }

    const result = await djangoSend('POST', `/quizzes/games/${code}/${path}`, body, GameStateSchema);

    if (!result.ok) {
        return { ok: false, message: result.status === 404 ? GAME_NOT_FOUND : result.message, code: result.code };
    }

    // Leaving and reporting answer 204, without a state.
    return { ok: true, state: result.data ? toPublicState(result.data) : null };
}

export async function startGameAction(code: string): Promise<GameActionResult> {
    return sendToGame(code, 'start/');
}

/** Record an answer. The state that comes back does not say whether it was right. */
export async function answerGameAction(code: string, questionId: number, choiceId: number): Promise<GameActionResult> {
    const [question, choice] = [parseId(questionId), parseId(choiceId)];

    if (!question || !choice) {
        return { ok: false, message: 'That question is not open.' };
    }

    return sendToGame(code, 'answers/', { question_id: question, choice_id: choice });
}

export async function leaveGameAction(code: string): Promise<GameActionResult> {
    const result = await sendToGame(code, 'leave/');

    // Already gone, for example in another tab.
    return !result.ok && result.code === 'left_game' ? { ok: true, state: null } : result;
}

async function sendToPlayer(code: string, playerId: number, path: string): Promise<GameActionResult> {
    const player = parseId(playerId);

    return player ? sendToGame(code, `players/${player}/${path}`) : { ok: false, message: 'This player could not be found.' };
}

/** Take someone out of the lobby. They cannot join this game again. */
export async function removePlayerAction(code: string, playerId: number): Promise<GameActionResult> {
    return sendToPlayer(code, playerId, 'remove/');
}

/** Tell staff about an offensive name. */
export async function reportNameAction(code: string, playerId: number): Promise<GameActionResult> {
    return sendToPlayer(code, playerId, 'report-name/');
}

/** Ten rows and a "Show more" button fit below the lobby's own buttons. */
const INVITEES_PAGE_SIZE = 10;
const SEARCH_MAX_LENGTH = 100;

/** The host's followers, with who is invited or here already. */
export async function loadInviteesAction(
    codeInput: string,
    search: string,
    page: number,
): Promise<{ ok: true; people: Invitee[]; hasMore: boolean } | RequestFailure> {
    const code = parseGameCode(codeInput);

    if (!code) {
        return { ok: false, message: GAME_NOT_FOUND };
    }

    const query = new URLSearchParams({
        search: String(search).trim().slice(0, SEARCH_MAX_LENGTH),
        page: String(parseId(page) ?? 1),
        page_size: String(INVITEES_PAGE_SIZE),
    });
    const result = await djangoGet(`/quizzes/games/${code}/invitees/?${query}`, InviteeListSchema);

    return result.ok
        ? { ok: true, people: result.data.results, hasMore: result.data.next !== null }
        : { ok: false, message: result.status === 404 ? GAME_NOT_FOUND : result.message };
}

/** Invite a follower. They get a notification, but no place in the game. */
export async function inviteFollowerAction(codeInput: string, username: string): Promise<{ ok: true; state: InviteState } | RequestFailure> {
    const code = parseGameCode(codeInput);

    if (!code) {
        return { ok: false, message: GAME_NOT_FOUND };
    }

    const result = await djangoSend('POST', `/quizzes/games/${code}/invites/`, { username: String(username) }, InviteResultSchema);

    return result.ok
        ? { ok: true, state: result.data.invite_state }
        : { ok: false, message: result.status === 404 ? 'This person cannot be invited any more.' : result.message };
}

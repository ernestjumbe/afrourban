import type { GamePlayer, GamePreview, GameState } from '@/app/quizzes/games/_lib/schemas';

/** Games as Django sends them. `Leo` is the player looking at the page. */

const quiz = { id: 4, title: 'Highlife legends', question_count: 3, tags: [{ id: 1, name: 'Music' }] };

export function gamePlayer(id: number, name: string, changes: Partial<GamePlayer> = {}): GamePlayer {
    return { id, name, seat: id, is_host: id === 1, is_away: false, has_answered: false, can_be_reported: false, ...changes };
}

export const gamePreview: GamePreview = {
    view: 'preview',
    code: 'K7MPQ4',
    status: 'lobby',
    quiz,
    host_name: 'Amina',
    player_count: 3,
    max_players: 6,
    can_join: true,
    my_status: null,
    my_name: 'Leo',
};

export const lobbyState: GameState = {
    view: 'player',
    code: 'K7MPQ4',
    status: 'lobby',
    closed_reason: '',
    phase: 'lobby',
    phase_ends_in_ms: null,
    quiz,
    position: null,
    total_questions: 3,
    max_players: 6,
    me: { player_id: 2, is_host: false, has_answered: false, selected_choice_id: null, attempt_id: null },
    players: [gamePlayer(1, 'Amina'), gamePlayer(2, 'Leo'), gamePlayer(3, 'Sara', { is_away: true })],
    question: null,
    results: null,
};

/** The same lobby as Amina sees it. */
export const hostLobbyState: GameState = {
    ...lobbyState,
    me: { ...lobbyState.me, player_id: 1, is_host: true },
    players: [gamePlayer(1, 'Amina'), gamePlayer(2, 'Leo', { can_be_reported: true }), gamePlayer(3, 'Player 3', { is_away: true })],
};

export const countdownState: GameState = {
    ...lobbyState,
    status: 'playing',
    phase: 'countdown',
    phase_ends_in_ms: 4000,
    position: 2,
    me: { ...lobbyState.me, attempt_id: 88 },
};

export const questionState: GameState = {
    ...countdownState,
    phase: 'question',
    phase_ends_in_ms: 20_000,
    question: {
        id: 51,
        text: 'Who recorded “Sweet Mother”?',
        time_limit_seconds: 20,
        choices: [
            { id: 510, text: 'Prince Nico Mbarga', image_url: null },
            { id: 511, text: null, image_url: '/media/e.t.png', image_small_url: '/media/e.t-small.png' },
        ],
    },
};

export const answeredState: GameState = {
    ...questionState,
    me: { ...questionState.me, has_answered: true, selected_choice_id: 510 },
    players: [gamePlayer(1, 'Amina'), gamePlayer(2, 'Leo', { has_answered: true }), gamePlayer(3, 'Sara', { is_away: true })],
};

export const finishedState: GameState = {
    ...countdownState,
    status: 'finished',
    phase: 'finished',
    phase_ends_in_ms: null,
    position: 3,
    results: [
        { player_id: 1, name: 'Amina', place: 1, correct_count: 3, answer_time_ms: 12_400, has_left: false },
        { player_id: 2, name: 'Leo', place: 2, correct_count: 1, answer_time_ms: 30_000, has_left: false },
        { player_id: 3, name: 'Sara', place: null, correct_count: null, answer_time_ms: null, has_left: true },
    ],
};

/** The same results with what Django says about the profiles: Amina is public, Sara private, and Leo is the viewer. */
export const finishedWithMembers: GameState = {
    ...finishedState,
    results: finishedState.results!.map((result) => ({
        ...result,
        member: {
            1: { username: 'amina', is_private: false, follow_state: 'none' as const },
            2: null,
            3: { username: 'sara', is_private: true, follow_state: 'none' as const },
        }[result.player_id],
    })),
};

export const closedState: GameState = { ...lobbyState, status: 'closed', phase: 'closed', closed_reason: 'host_left' };

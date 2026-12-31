import { toPublicQuestion } from '../../_lib/public-choice';

import type { GameState } from './schemas';

/** Server only. Turns picture addresses into ones the browser can reach. Every state sent to the browser goes through here. */
export function toPublicState(state: GameState): GameState {
    if (!state.question) {
        return state;
    }

    return { ...state, question: toPublicQuestion(state.question) };
}

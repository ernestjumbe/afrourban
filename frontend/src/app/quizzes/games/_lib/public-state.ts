import { toPublicChoice } from '../../_lib/public-choice';

import type { GameState } from './schemas';

/** Server only. Turns picture addresses into ones the browser can reach. Every state sent to the browser goes through here. */
export function toPublicState(state: GameState): GameState {
    if (!state.question) {
        return state;
    }

    const choices = state.question.choices.map(toPublicChoice);

    return { ...state, question: { ...state.question, choices } };
}

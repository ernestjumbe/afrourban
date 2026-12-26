import { publicMediaUrl } from '@/lib/api/media';

import type { GameState } from './schemas';

/** Server only. Turns picture addresses into ones the browser can reach. Every state sent to the browser goes through here. */
export function toPublicState(state: GameState): GameState {
    if (!state.question) {
        return state;
    }

    const choices = state.question.choices.map((choice) => ({ ...choice, image_url: publicMediaUrl(choice.image_url) }));

    return { ...state, question: { ...state.question, choices } };
}

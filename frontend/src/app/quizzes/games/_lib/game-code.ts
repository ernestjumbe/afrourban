/** Six characters. The letters and digits that look alike (I, L, O, U, 0, 1) are never used. */
const GAME_CODE = /^[A-HJKMNP-TV-Z2-9]{6}$/;

/** The code as Django writes it, from what someone typed or opened, or null when it cannot be one. */
export function parseGameCode(value: unknown): string | null {
    if (typeof value !== 'string') {
        return null;
    }

    const code = value.replace(/[\s-]+/g, '').toUpperCase();

    return GAME_CODE.test(code) ? code : null;
}

/** One address for the whole game: joining, the lobby, playing and the results. */
export function gamePath(code: string): string {
    return `/quizzes/games/${code}`;
}

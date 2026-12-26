import type { GameResult } from './schemas';

const ORDINAL = new Intl.PluralRules('en-GB', { type: 'ordinal' });
const SUFFIXES: Record<string, string> = { one: 'st', two: 'nd', few: 'rd' };

/** `1st`, `2nd`, `3rd`, `4th`. */
export function placeLabel(place: number): string {
    return `${place}${SUFFIXES[ORDINAL.select(place)] ?? 'th'}`;
}

/** Total answer time, such as `12.4 seconds`. Django sends whole tenths, so this shows exactly what was compared. */
export function answerTime(milliseconds: number): string {
    return `${(milliseconds / 1000).toFixed(1)} seconds`;
}

/** First place counts as winning only with a right answer. Otherwise the fastest wrong player would win. */
export function isWinner(result: GameResult): boolean {
    return result.place === 1 && (result.correct_count ?? 0) > 0;
}

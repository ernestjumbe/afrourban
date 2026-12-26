import type { StoryRow } from '@/app/og/_lib/StoryCard';

import type { GameState } from './schemas';

/** Longer names would not fit in the headline. They are still in the ranking. */
const MAX_HEADLINE_NAME = 12;
const MAX_KIND = 28;
const SEAT_NAME = /^Player \d$/;

/** `Leo won our quiz`, or the plain words when several people won, nobody did, or the name does not fit. */
export function storyHeadline(rows: Pick<StoryRow, 'name' | 'isWinner'>[]): string {
    const winners = rows.filter((row) => row.isWinner);
    const name = winners[0]?.name ?? '';

    return winners.length === 1 && [...name].length <= MAX_HEADLINE_NAME && !SEAT_NAME.test(name) ? `${name} won our quiz` : 'Our quiz results';
}

/** `Geography quiz, 5 questions, 6 players`: what the ranking is about, for people who were not there. */
export function storyFacts(state: Pick<GameState, 'quiz' | 'total_questions'>, players: number): string {
    const tags = state.quiz.tags.map((tag) => tag.name).join(', ');
    const kind = tags && tags.length <= MAX_KIND ? `${tags} quiz` : 'Quiz';
    const count = (number: number, word: string) => `${number} ${word}${number === 1 ? '' : 's'}`;

    return `${kind}, ${count(state.total_questions, 'question')}, ${count(players, 'player')}`;
}

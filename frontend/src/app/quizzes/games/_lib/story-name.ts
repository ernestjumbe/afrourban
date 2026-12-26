import coverage from '@/app/fonts/share-font-coverage.json';

/** Emoji, flags, their modifiers, and characters that cannot be seen. */
const NOT_LETTERS =
    /[\p{Extended_Pictographic}\p{Emoji_Modifier}\p{Regional_Indicator}\p{Cc}\u200b-\u200f\u2028-\u202e\u2060-\u206f\u20e3\ufe00-\ufe0f\ufeff\u{e0000}-\u{e01ef}]/gu;

function isCovered(letter: string): boolean {
    const code = letter.codePointAt(0) ?? 0;

    // First and last code point of each run.
    for (let index = 0; index < coverage.length; index += 2) {
        if (code >= coverage[index]! && code <= coverage[index + 1]!) {
            return true;
        }
    }

    return false;
}

/**
 * A player's name as the story image can draw it. `next/og` sends letters that
 * our fonts lack, and emoji, to other companies. Names must never go there, so
 * a name with such a letter becomes `Player` and the seat number.
 */
export function storyName(name: string, seat: number): string {
    const letters = name.normalize('NFC').replace(NOT_LETTERS, '').replace(/\s+/g, ' ').trim();

    return letters && [...letters].every(isCovered) ? letters : `Player ${seat}`;
}

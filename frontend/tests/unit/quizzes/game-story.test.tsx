import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { StoryShare } from '@/app/quizzes/games/_components/StoryShare';
import { storyName } from '@/app/quizzes/games/_lib/story-name';
import { storyFacts, storyHeadline } from '@/app/quizzes/games/_lib/story-words';

import { finishedState } from './game-fixtures';

describe('names in the picture', () => {
    it.each([
        ['Amina Diallo', 'Amina Diallo'],
        ['Ọlá Ṣadé Kwabɛna Ŋ', 'Ọlá Ṣadé Kwabɛna Ŋ'],
        ['  Leo 🎉👩🏾‍🎤 🇬🇭 ', 'Leo'],
        ['🔥🔥', 'Player 4'],
        ['ሰላም ተስፋዬ', 'ሰላም ተስፋዬ'],
        ['Selam ሰላም', 'Selam ሰላም'],
        ['محمد', 'Player 4'],
        ['Leo 王', 'Player 4'],
        ['', 'Player 4'],
    ])('%s becomes %s', (name, expected) => {
        expect(storyName(name, 4)).toBe(expected);
    });
});

describe('words in the picture', () => {
    it.each([
        ['one winner', ['Leo'], 'Leo won our quiz'],
        ['a shared first place', ['Leo', 'Amina'], 'Our quiz results'],
        ['nobody right', [], 'Our quiz results'],
        ['a long name', ['Oluwaseun Adébáyò'], 'Our quiz results'],
        ['no name', ['Player 3'], 'Our quiz results'],
    ])('say what happened: %s', (_case, winners, expected) => {
        const rows = [...winners.map((name) => ({ name, isWinner: true })), { name: 'Sara', isWinner: false }];
        expect(storyHeadline(rows)).toBe(expected);
    });

    it('say what the ranking is about', () => {
        expect(storyFacts(finishedState, 2)).toBe('Music quiz, 3 questions, 2 players');
        const quiz = { ...finishedState.quiz, tags: [] };
        expect(storyFacts({ quiz, total_questions: 1 }, 2)).toBe('Quiz, 1 question, 2 players');
    });
});

describe('sharing the picture', () => {
    const fetchMock = vi.fn();
    const share = vi.fn();

    beforeEach(() => {
        vi.clearAllMocks();
        fetchMock.mockResolvedValue({ ok: true, blob: async () => new Blob(['png']) });
        vi.stubGlobal('fetch', fetchMock);
        URL.createObjectURL = vi.fn(() => 'blob:story');
        URL.revokeObjectURL = vi.fn();
    });

    afterEach(() => vi.unstubAllGlobals());

    it('describes the ranking and always offers to save', async () => {
        vi.stubGlobal('navigator', {});
        const { unmount } = render(<StoryShare state={finishedState} />);
        expect(await screen.findByRole('img')).toHaveAccessibleName(
            'Picture of the ranking of Highlife legends: 1st Amina, 3 of 3; 2nd Leo, 1 of 3.',
        );
        expect(screen.getByRole('link', { name: 'Save image' })).toHaveAttribute('download', 'afrourban-quiz-K7MPQ4.png');
        expect(screen.queryByRole('button', { name: 'Share image' })).not.toBeInTheDocument();
        unmount();
        expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:story');
    });

    it('shares the loaded file at once, and closing the sheet is no error', async () => {
        share.mockRejectedValue(new DOMException('closed', 'AbortError'));
        vi.stubGlobal('navigator', { share, canShare: () => true });
        render(<StoryShare state={finishedState} />);
        fireEvent.click(await screen.findByRole('button', { name: 'Share image' }));
        expect(share.mock.calls[0]?.[0].files[0].type).toBe('image/png');
        expect(fetchMock).toHaveBeenCalledTimes(1);
        expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    });

    it('says when the picture failed and tries again', async () => {
        vi.stubGlobal('navigator', {});
        fetchMock.mockResolvedValueOnce({ ok: false });
        render(<StoryShare state={finishedState} />);
        expect(await screen.findByRole('alert')).toHaveTextContent('We could not make the picture.');
        fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
        expect(await screen.findByRole('img')).toBeInTheDocument();
    });
});

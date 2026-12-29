import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';

import { SavedQuizRows } from '@/app/quizzes/_components/SavedQuizRows';
import type { Quiz } from '@/app/quizzes/_lib/schemas';

const quiz = (changes: Partial<Quiz> = {}): Quiz => ({
    id: 4,
    title: 'Highlife legends',
    difficulty: 'easy',
    question_count: 5,
    tags: [{ id: 2, name: 'Music', kind: 'topic', colour: 'music' }],
    countries: [{ code: 'GH', name: 'Ghana' }],
    regions: [],
    ...changes,
});

const FACTS = 'Music quiz, Ghana, easy, 5 questions';

it.each([
    [{}, FACTS],
    [{ best_correct_count: 3, best_total_questions: 5 }, `${FACTS}. Your best: 3 of 5`],
    [{ has_attempt_in_progress: true }, `${FACTS}. Not finished`],
    [{ has_attempt_in_progress: true, best_correct_count: 3, best_total_questions: 5 }, `${FACTS}. Not finished. Your best: 3 of 5`],
] as [Partial<Quiz>, string][])('says what the quiz is and how the player has done: %o', (changes, note) => {
    render(<SavedQuizRows quizzes={[quiz(changes)]} />);

    expect(screen.getByText(note)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Highlife legends' })).toHaveAttribute('href', '/quizzes/4');
    expect(screen.getByRole('listitem')).toHaveClass('topic-music');
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
});

it('draws an action in each row', () => {
    render(<SavedQuizRows quizzes={[quiz(), quiz({ id: 5, title: 'Capitals' })]} renderAction={({ title }) => <button>Remove {title}</button>} />);

    expect(screen.getAllByRole('button').map((button) => button.textContent)).toEqual(['Remove Highlife legends', 'Remove Capitals']);
});

import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';

import { DailyQuestion } from '@/app/quizzes/_components/DailyQuestion';
import { checkDailyAnswerAction } from '@/app/quizzes/actions';

vi.mock('@/app/quizzes/actions', () => ({ checkDailyAnswerAction: vi.fn() }));

const data = {
    question: {
        id: 20,
        text: 'Who makes adire?',
        choices: [
            { id: 77, text: 'Zulu', image_url: null },
            { id: 78, text: 'Yoruba', image_url: null },
        ],
    },
    quiz: { id: 4, title: 'Cloth, Pattern and Style', difficulty: 'easy', question_count: 4, tags: [{ id: 4, name: 'Fashion' }] },
};

const check = vi.mocked(checkDailyAnswerAction);

beforeEach(() => {
    check.mockReset();
    render(<DailyQuestion data={data} />);
});

it('says which answer was right after a wrong one, and takes one answer only', async () => {
    check.mockResolvedValue({ ok: true, isCorrect: false, correctChoiceId: 78 });

    fireEvent.click(screen.getByRole('button', { name: 'Zulu' }));

    expect(await screen.findByText('Not this time. The answer is Yoruba.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Zulu/ })).toHaveTextContent('Your answer');
    expect(screen.getByRole('button', { name: /Yoruba/ })).toHaveTextContent('Right answer');
    expect(screen.getByRole('link', { name: 'Create an account to keep playing' })).toHaveAttribute('href', '/registration?question=20');

    fireEvent.click(screen.getByRole('button', { name: /Yoruba/ }));
    expect(check).toHaveBeenCalledExactlyOnceWith(20, 77);
});

it('says so when the answer is right', async () => {
    check.mockResolvedValue({ ok: true, isCorrect: true, correctChoiceId: 78 });

    fireEvent.click(screen.getByRole('button', { name: 'Yoruba' }));

    expect(await screen.findByText('That is right.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Yoruba/ })).toHaveTextContent('Your answer, right');
});

it('lets the visitor try again when the check fails', async () => {
    check.mockRejectedValueOnce(new Error('offline'));
    check.mockResolvedValueOnce({ ok: true, isCorrect: true, correctChoiceId: 78 });

    fireEvent.click(screen.getByRole('button', { name: 'Yoruba' }));
    expect(await screen.findByText(/could not reach the site/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Yoruba' }));
    expect(await screen.findByText('That is right.')).toBeInTheDocument();
});

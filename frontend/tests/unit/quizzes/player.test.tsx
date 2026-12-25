import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

import { QuizPlayer } from '@/app/quizzes/_components/QuizPlayer';
import { answerQuestionAction, nextQuestionAction, type PlayStep } from '@/app/quizzes/actions';

const refresh = vi.fn();
const router = { refresh };
vi.mock('next/navigation', () => ({ useRouter: () => router }));
vi.mock('@/app/quizzes/actions', () => ({ answerQuestionAction: vi.fn(), nextQuestionAction: vi.fn(), startQuizAction: vi.fn() }));

const question = (id: number, position: number): PlayStep => ({
    kind: 'question',
    id,
    text: `Question number ${id}?`,
    choices: [
        { id: id * 10, text: 'Accra', image_url: null },
        { id: id * 10 + 1, text: null, image_url: '/media/lagos.png' },
    ],
    position,
    total: 2,
    secondsLeft: 30,
});

const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

beforeEach(() => {
    vi.useFakeTimers();
    vi.resetAllMocks();
    vi.mocked(nextQuestionAction).mockResolvedValue(question(1, 1));
});

afterEach(() => {
    vi.useRealTimers();
});

async function play() {
    render(<QuizPlayer attemptId={5} quizId={3} title="Capitals" total={2} topic="topic-history" />);
    await wait(1);
}

it('asks each question, weaves a strip for each answer and then loads the result', async () => {
    await play();
    expect(screen.getByRole('heading', { name: 'Question number 1?' })).toHaveFocus();
    expect(screen.getByRole('img', { name: 'Picture 2' })).toBeInTheDocument();

    vi.mocked(answerQuestionAction).mockResolvedValueOnce(question(2, 2)).mockResolvedValueOnce({ kind: 'over' });
    fireEvent.click(screen.getByRole('button', { name: 'Accra' }));
    fireEvent.click(screen.getByRole('button', { name: 'Picture 2' }));
    await wait(1);

    expect(answerQuestionAction).toHaveBeenCalledTimes(1);
    expect(answerQuestionAction).toHaveBeenCalledWith(5, 1, 10);
    expect(screen.getByRole('heading', { name: 'Question number 2?' })).toHaveFocus();
    expect(screen.getByRole('img', { name: 'Your cloth so far: 1 of 2 strips woven' })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Accra' }));
    await wait(1);
    expect(refresh).toHaveBeenCalledTimes(1);
});

it('moves on by itself when the time is up', async () => {
    await play();
    await wait(10_000);
    expect(screen.getByRole('timer')).toHaveTextContent('20 seconds left');

    vi.mocked(nextQuestionAction).mockResolvedValue(question(2, 2));
    await wait(20_500);
    expect(screen.getByRole('timer')).toHaveTextContent('Time is up');
    expect(nextQuestionAction).toHaveBeenCalledTimes(1);

    await wait(2_500);
    expect(screen.getByRole('heading', { name: 'Question number 2?' })).toBeInTheDocument();
    expect(screen.getByRole('timer')).toHaveTextContent('30 seconds left');
});

it('offers another try when the connection fails', async () => {
    await play();
    vi.mocked(answerQuestionAction).mockRejectedValue(new Error('offline'));
    fireEvent.click(screen.getByRole('button', { name: 'Accra' }));
    await wait(1);
    expect(screen.getByRole('alert')).toHaveTextContent('We could not reach the site.');

    fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
    await wait(1);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

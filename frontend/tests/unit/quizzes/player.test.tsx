import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

import { QuizPlayer } from '@/app/quizzes/_components/QuizPlayer';
import { ResultTitle } from '@/app/quizzes/_components/ResultTitle';
import { markFinished, takeFinished } from '@/app/quizzes/_lib/just-finished';
import { answerQuestionAction, nextQuestionAction, type PlayStep } from '@/app/quizzes/actions';

import { addDialogMethods, questionImage } from './dialog';

const refresh = vi.fn();
const router = { refresh };
vi.mock('next/navigation', () => ({ useRouter: () => router }));
vi.mock('@/app/quizzes/actions', () => ({ answerQuestionAction: vi.fn(), nextQuestionAction: vi.fn(), startQuizAction: vi.fn(), bookmarkQuizAction: vi.fn(), removeQuizBookmarkAction: vi.fn() }));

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
    timeLimit: 30,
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

it('stops when the time is up, and starts the next clock only when asked', async () => {
    await play();
    await wait(10_000);
    expect(screen.getByRole('timer')).toHaveTextContent('20 seconds left');
    expect(screen.getByRole('timer')).not.toHaveClass('is-low');
    await wait(15_500);
    expect(screen.getByRole('timer')).toHaveClass('is-low');

    await wait(4_600);
    expect(screen.getByRole('heading', { name: 'Time ran out on this question' })).toHaveFocus();
    expect(screen.queryByRole('button', { name: 'Accra' })).not.toBeInTheDocument();
    await wait(600_000);
    expect(nextQuestionAction).toHaveBeenCalledTimes(1);

    vi.mocked(nextQuestionAction).mockResolvedValue(question(2, 2));
    fireEvent.click(screen.getByRole('button', { name: 'Next question' }));
    await wait(1);
    expect(screen.getByRole('heading', { name: 'Question number 2?' })).toHaveFocus();
    expect(screen.getByRole('timer')).toHaveTextContent('30 seconds left');
});

it('waits for Django to close the question before asking for the next one', async () => {
    await play();
    await wait(30_000);

    fireEvent.click(screen.getByRole('button', { name: 'Next question' }));
    fireEvent.click(screen.getByRole('button', { name: 'One moment…' }));
    await wait(2_000);
    expect(nextQuestionAction).toHaveBeenCalledTimes(1);
    await wait(600);
    expect(nextQuestionAction).toHaveBeenCalledTimes(2);
});

it('says so when an answer arrives too late, and offers the result after the last question', async () => {
    vi.mocked(nextQuestionAction).mockResolvedValue(question(2, 2));
    await play();
    vi.mocked(answerQuestionAction).mockResolvedValue({ kind: 'late' });
    fireEvent.click(screen.getByRole('button', { name: 'Accra' }));
    await wait(1);
    expect(screen.getByRole('heading', { name: 'Time ran out on this question' })).toBeInTheDocument();

    vi.mocked(nextQuestionAction).mockResolvedValue({ kind: 'over' });
    fireEvent.click(screen.getByRole('button', { name: 'See your result' }));
    await wait(1);
    expect(refresh).toHaveBeenCalledTimes(1);
});

it('focuses the score once, right after playing', async () => {
    vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined);
    const { unmount } = render(<ResultTitle attemptId={9}>1 of 2</ResultTitle>);
    expect(screen.getByRole('heading', { name: '1 of 2' })).not.toHaveFocus();
    unmount();

    markFinished(9);
    render(<ResultTitle attemptId={9}>1 of 2</ResultTitle>);
    expect(screen.getByRole('heading', { name: '1 of 2' })).toHaveFocus();
    expect(takeFinished(9)).toBe(false);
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

it('shows the image of a question, and enlarging it sends no answer', async () => {
    addDialogMethods();
    vi.mocked(nextQuestionAction).mockResolvedValue({ ...question(1, 1), ...questionImage });
    await play();
    fireEvent.click(screen.getByRole('button', { name: /Enlarge image/ }));
    expect(screen.getByRole('dialog')).toHaveTextContent('30 seconds left');
    await wait(10_000);
    expect(screen.getByRole('dialog')).toHaveTextContent('20 seconds left');
    expect(answerQuestionAction).not.toHaveBeenCalled();

    // Nobody may study it after the time (FR-13), also not in the larger view (FR-18).
    await wait(20_100);
    expect(screen.getByRole('heading', { name: 'Time ran out on this question' })).toBeInTheDocument();
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(screen.queryByRole('img', { name: 'A tower beside a river' })).not.toBeInTheDocument();
});

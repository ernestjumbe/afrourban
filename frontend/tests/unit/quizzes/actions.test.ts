import { beforeEach, describe, expect, it, vi } from 'vitest';

import {
    answerQuestionAction,
    bookmarkQuizAction,
    checkDailyAnswerAction,
    nextQuestionAction,
    removeQuizBookmarkAction,
    startQuizAction,
} from '@/app/quizzes/actions';
import { djangoPublicPost, djangoSend } from '@/lib/api/django-client';
import { initialFormState } from '@/lib/forms/form-state';

vi.mock('@/lib/env', () => ({ getReservedServerConfig: () => ({ apiUrl: 'http://django:8000/api/v1' }) }));
vi.mock('@/lib/api/django-client', () => ({ djangoSend: vi.fn(), djangoPublicPost: vi.fn() }));
vi.mock('next/navigation', () => ({
    redirect: vi.fn((url: string) => {
        throw new Error(`redirect:${url}`);
    }),
}));

const ok = (data: unknown) => ({ ok: true as const, status: 200, data });
const fail = (status: number, code?: string) => ({ ok: false as const, status, fieldErrors: {}, message: 'No.', code });
const served = {
    position: 2,
    total_questions: 3,
    seconds_remaining: 20,
    question: { id: 9, text: 'Which?', choices: [{ id: 1, text: 'This', image_url: null }] },
};

beforeEach(() => {
    vi.mocked(djangoSend).mockReset();
});

function form(quizId: string) {
    const data = new FormData();
    data.set('quiz_id', quizId);
    return data;
}

describe('startQuizAction', () => {
    it('starts an attempt and goes to it', async () => {
        vi.mocked(djangoSend).mockResolvedValue(ok({ id: 5 }));

        await expect(startQuizAction(initialFormState, form('3'))).rejects.toThrow('redirect:/quizzes/attempts/5');
        expect(vi.mocked(djangoSend).mock.calls[0]?.slice(0, 2)).toEqual(['POST', '/quizzes/3/attempts/']);
    });

    it('reports a quiz that cannot start, and rejects a bad id without calling the API', async () => {
        vi.mocked(djangoSend).mockResolvedValue(fail(409, 'quiz_unavailable'));

        expect(await startQuizAction(initialFormState, form('3'))).toMatchObject({ status: 'error', message: 'No.' });
        expect(await startQuizAction(initialFormState, form('../1'))).toMatchObject({ status: 'error' });
        expect(djangoSend).toHaveBeenCalledTimes(1);
    });
});

describe('nextQuestionAction', () => {
    it('returns the question', async () => {
        vi.mocked(djangoSend).mockResolvedValue(ok(served));

        expect(await nextQuestionAction(5)).toMatchObject({ kind: 'question', id: 9, position: 2, total: 3, secondsLeft: 20 });
    });

    it('passes the image on with an address the browser can reach', async () => {
        const image = { image_url: 'http://django:8000/media/t.webp', image_small_url: 'http://django:8000/media/t-small.webp', image_description: 'A tower' };
        vi.mocked(djangoSend).mockResolvedValue(ok({ ...served, question: { ...served.question, ...image } }));

        expect(await nextQuestionAction(5)).toMatchObject({ image_url: '/media/t.webp', image_small_url: '/media/t-small.webp', image_description: 'A tower' });
    });

    it('works out the time limit, also when the clock has been running', async () => {
        vi.mocked(djangoSend).mockResolvedValue(
            ok({ ...served, seconds_remaining: 7, served_at: '2026-12-25T10:00:00.250Z', deadline_at: '2026-12-25T10:00:20.250Z' }),
        );

        expect(await nextQuestionAction(5)).toMatchObject({ secondsLeft: 7, timeLimit: 20 });
    });

    it.each([ok({ ...served, question: null, position: null }), fail(409, 'attempt_not_in_progress')])('says when the attempt is over', async (result) => {
        vi.mocked(djangoSend).mockResolvedValue(result);

        expect(await nextQuestionAction(5)).toEqual({ kind: 'over' });
    });
});

describe('answerQuestionAction', () => {
    it('stops at a question answered too late', async () => {
        vi.mocked(djangoSend).mockResolvedValue(ok({ status: 'in_progress', result: 'timed_out' }));

        expect(await answerQuestionAction(5, 9, 1)).toEqual({ kind: 'late' });
        expect(djangoSend).toHaveBeenCalledTimes(1);
    });

    it('records the answer and gets the next question', async () => {
        vi.mocked(djangoSend)
            .mockResolvedValueOnce(ok({ status: 'in_progress', result: 'recorded' }))
            .mockResolvedValueOnce(ok(served));

        expect(await answerQuestionAction(5, 8, 1)).toMatchObject({ kind: 'question', id: 9 });
        expect(vi.mocked(djangoSend).mock.calls[0]?.slice(0, 3)).toEqual([
            'POST',
            '/quizzes/attempts/5/answers/',
            { question_id: 8, choice_id: 1 },
        ]);
    });

    it('stops after the last answer', async () => {
        vi.mocked(djangoSend).mockResolvedValue(ok({ status: 'completed', result: 'recorded' }));

        expect(await answerQuestionAction(5, 8, 1)).toEqual({ kind: 'over' });
        expect(djangoSend).toHaveBeenCalledTimes(1);
    });

    it('carries on when the question was already dealt with elsewhere', async () => {
        vi.mocked(djangoSend).mockResolvedValueOnce(fail(409, 'not_current_question')).mockResolvedValueOnce(ok(served));

        expect(await answerQuestionAction(5, 8, 1)).toMatchObject({ kind: 'question' });
    });

    it('reports other failures', async () => {
        vi.mocked(djangoSend).mockResolvedValue(fail(503));

        expect(await answerQuestionAction(5, 8, 1)).toEqual({ kind: 'error', message: 'No.' });
    });
});

describe('checkDailyAnswerAction', () => {
    it('sends the answer without a session and returns the right choice', async () => {
        vi.mocked(djangoPublicPost).mockResolvedValue(ok({ is_correct: false, correct_choice_id: 78, image_credit: 'Photo: Ama' }));

        expect(await checkDailyAnswerAction(20, 77)).toEqual({ ok: true, isCorrect: false, correctChoiceId: 78, imageCredit: 'Photo: Ama' });
        expect(vi.mocked(djangoPublicPost).mock.calls[0]?.slice(0, 2)).toEqual([
            '/quizzes/question-of-the-day/answers/',
            { question_id: 20, choice_id: 77 },
        ]);
    });

    it('says there is a new question when the day has changed', async () => {
        vi.mocked(djangoPublicPost).mockResolvedValue(fail(404));

        expect(await checkDailyAnswerAction(20, 77)).toEqual({ ok: false, message: expect.stringContaining('new question') });
    });
});

describe('bookmark actions', () => {
    it.each([
        [bookmarkQuizAction, 'POST', true],
        [removeQuizBookmarkAction, 'DELETE', false],
    ] as const)('%o sends %s', async (action, method, isBookmarked) => {
        vi.mocked(djangoSend).mockResolvedValue(ok({ is_bookmarked: isBookmarked }));

        expect(await action(7)).toEqual({ ok: true, isBookmarked });
        expect(vi.mocked(djangoSend).mock.calls[0]!.slice(0, 3)).toEqual([method, '/quizzes/7/bookmark/', null]);
    });

    it.each([0, -1, 1.5, Number.NaN, '7/../8' as unknown as number, null as unknown as number])('never put %o in an API path', async (id) => {
        expect((await bookmarkQuizAction(id)).ok).toBe(false);
        expect((await removeQuizBookmarkAction(id)).ok).toBe(false);
        expect(djangoSend).not.toHaveBeenCalled();
    });

    it('say in words that a quiz is gone, and pass other messages on', async () => {
        vi.mocked(djangoSend).mockResolvedValueOnce(fail(404)).mockResolvedValueOnce(fail(503));

        expect(await bookmarkQuizAction(7)).toEqual({ ok: false, message: 'This quiz is not here any more.' });
        expect(await bookmarkQuizAction(7)).toEqual({ ok: false, message: 'No.' });
    });
});

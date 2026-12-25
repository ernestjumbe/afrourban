'use server';

import { redirect } from 'next/navigation';

import { djangoSend, type ApiFailure } from '@/lib/api/django-client';
import { publicMediaUrl } from '@/lib/api/media';
import { formError, type FormState } from '@/lib/forms/form-state';
import { parseId } from '@/lib/parse-id';

import { AnswerResultSchema, AttemptSchema, ServedQuestionSchema, type Choice } from './_lib/schemas';

/**
 * Quiz Server Actions. Django owns the questions, the timer and the score; it
 * never says whether an answer was right until the attempt is completed.
 */

export type PlayStep =
    | { kind: 'question'; id: number; text: string; choices: Choice[]; position: number; total: number; secondsLeft: number }
    /** The attempt is over, or is no longer in progress. Reload the page to see how it ended. */
    | { kind: 'over' }
    | { kind: 'error'; message: string };

const NOT_FOUND_MESSAGE = 'This quiz could not be found.';

/** Start a new attempt and go to it. Django abandons one already in progress. */
export async function startQuizAction(_state: FormState, formData: FormData): Promise<FormState> {
    const quizId = parseId(formData.get('quiz_id'));

    if (!quizId) {
        return formError(NOT_FOUND_MESSAGE);
    }

    const result = await djangoSend('POST', `/quizzes/${quizId}/attempts/`, null, AttemptSchema);

    if (!result.ok) {
        return formError(result.status === 404 ? NOT_FOUND_MESSAGE : result.message);
    }

    redirect(`/quizzes/attempts/${result.data.id}`);
}

function failedStep(result: ApiFailure): PlayStep {
    return result.code === 'attempt_not_in_progress'
        ? { kind: 'over' }
        : { kind: 'error', message: result.status === 404 ? NOT_FOUND_MESSAGE : result.message };
}

/** Get the current question. Asking again returns the same one and does not restart its timer. */
export async function nextQuestionAction(attemptId: number): Promise<PlayStep> {
    const id = parseId(attemptId);

    if (!id) {
        return { kind: 'error', message: NOT_FOUND_MESSAGE };
    }

    const result = await djangoSend('POST', `/quizzes/attempts/${id}/next-question/`, null, ServedQuestionSchema);

    if (!result.ok) {
        return failedStep(result);
    }

    const { question, position, total_questions: total, seconds_remaining: secondsLeft } = result.data;

    if (!question) {
        return { kind: 'over' };
    }

    return {
        kind: 'question',
        id: question.id,
        text: question.text,
        choices: question.choices.map((choice) => ({ ...choice, image_url: publicMediaUrl(choice.image_url) })),
        position: position ?? 1,
        total,
        secondsLeft: secondsLeft ?? 0,
    };
}

/** Record an answer, then get the next question. */
export async function answerQuestionAction(attemptId: number, questionId: number, choiceId: number): Promise<PlayStep> {
    const [id, question, choice] = [parseId(attemptId), parseId(questionId), parseId(choiceId)];

    if (!id || !question || !choice) {
        return { kind: 'error', message: NOT_FOUND_MESSAGE };
    }

    const result = await djangoSend(
        'POST',
        `/quizzes/attempts/${id}/answers/`,
        { question_id: question, choice_id: choice },
        AnswerResultSchema,
    );

    // The question was already answered or timed out, for example in another tab: carry on from where it is.
    const movedOn = !result.ok && (result.code === 'not_current_question' || result.code === 'no_question_served');

    if (!result.ok && !movedOn) {
        return failedStep(result);
    }

    if (result.ok && result.data.status !== 'in_progress') {
        return { kind: 'over' };
    }

    return nextQuestionAction(id);
}

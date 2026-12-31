'use server';

import { redirect } from 'next/navigation';

import { djangoPublicPost, djangoSend, type ApiFailure } from '@/lib/api/django-client';
import { BookmarkResultSchema, type BookmarkActionResult } from '@/lib/bookmarks';
import { formError, type FormState } from '@/lib/forms/form-state';
import { parseId } from '@/lib/parse-id';

import { toPublicQuestion } from './_lib/public-choice';
import { AnswerResultSchema, AttemptSchema, DailyResultSchema, ServedQuestionSchema, type Choice, type QuestionImageData } from './_lib/schemas';

/**
 * Quiz Server Actions. Django owns the questions, the timer and the score; it
 * never says whether an answer was right until the attempt is completed.
 */

export type PlayStep =
    | (QuestionImageData & {
          kind: 'question';
          id: number;
          text: string;
          choices: Choice[];
          position: number;
          total: number;
          secondsLeft: number;
          timeLimit: number;
      })
    /** The answer reached Django too late, so the question counts as a miss. */
    | { kind: 'late' }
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
    // Reloading also takes the attempt of a multiplayer game to that game.
    return result.code === 'attempt_not_in_progress' || result.code === 'attempt_in_game'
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

    const { question, position, total_questions: total, seconds_remaining, served_at, deadline_at } = result.data;

    if (!question) {
        return { kind: 'over' };
    }

    const shown = toPublicQuestion(question);
    const secondsLeft = seconds_remaining ?? 0;
    const timeLimit = served_at && deadline_at ? Math.round((Date.parse(deadline_at) - Date.parse(served_at)) / 1000) : 0;

    return {
        kind: 'question',
        id: question.id,
        text: question.text,
        choices: shown.choices,
        image_url: shown.image_url,
        image_small_url: shown.image_small_url,
        image_description: shown.image_description,
        position: position ?? 1,
        total,
        secondsLeft,
        timeLimit: Math.max(timeLimit, secondsLeft),
    };
}

/** Record an answer, then get the next question. A late answer stops there, so the player can see what happened. */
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

    if (result.ok && result.data.result === 'timed_out') {
        return { kind: 'late' };
    }

    return nextQuestionAction(id);
}

export type DailyAnswer = { ok: true; isCorrect: boolean; correctChoiceId: number; imageCredit?: string | null } | { ok: false; message: string };

/** Check an answer to the public question of the day. Needs no account and saves nothing. */
export async function checkDailyAnswerAction(questionId: number, choiceId: number): Promise<DailyAnswer> {
    const [question, choice] = [parseId(questionId), parseId(choiceId)];

    if (!question || !choice) {
        return { ok: false, message: NOT_FOUND_MESSAGE };
    }

    const result = await djangoPublicPost(
        '/quizzes/question-of-the-day/answers/',
        { question_id: question, choice_id: choice },
        DailyResultSchema,
    );

    if (!result.ok) {
        return {
            ok: false,
            message: result.status === 404 ? 'There is a new question now. Reload the page to see it.' : result.message,
        };
    }

    return { ok: true, isCorrect: result.data.is_correct, correctChoiceId: result.data.correct_choice_id, imageCredit: result.data.image_credit };
}

const GONE = 'This quiz is not here any more.';

/*
 * Bookmarks of the signed-in user. Neither action revalidates a page: on
 * `/account/quizzes` that would take a removed quiz away at once, and a wrong
 * press could not be undone. `BookmarkToggle` refreshes the pages that need it.
 */
async function changeBookmark(method: 'POST' | 'DELETE', quizId: number): Promise<BookmarkActionResult> {
    // Server actions can be called with anything.
    const id = parseId(quizId);

    if (!id) {
        return { ok: false, message: GONE };
    }

    const result = await djangoSend(method, `/quizzes/${id}/bookmark/`, null, BookmarkResultSchema);

    return result.ok
        ? { ok: true, isBookmarked: result.data.is_bookmarked }
        : { ok: false, message: result.status === 404 ? GONE : result.message };
}

export async function bookmarkQuizAction(quizId: number): Promise<BookmarkActionResult> {
    return changeBookmark('POST', quizId);
}

export async function removeQuizBookmarkAction(quizId: number): Promise<BookmarkActionResult> {
    return changeBookmark('DELETE', quizId);
}

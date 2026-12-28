import { z } from 'zod';

const DIFFICULTY_LABELS: Record<string, string> = {
    easy: 'Easy',
    intermediate: 'Intermediate',
    difficult: 'Difficult',
};

export function difficultyLabel(value: string): string {
    return DIFFICULTY_LABELS[value] ?? value;
}

/** `QuizListItemSerializer` in `backend/apps/quizzes/serializers.py`. */
export const QuizSchema = z.object({
    id: z.number().int(),
    title: z.string(),
    difficulty: z.string(),
    question_count: z.number().int(),
    tags: z.array(z.object({ id: z.number().int(), name: z.string() })),
    // The player's own progress. Only the quiz list has it.
    best_correct_count: z.number().int().nullish(),
    best_total_questions: z.number().int().nullish(),
    has_attempt_in_progress: z.boolean().optional(),
});

export type Quiz = z.infer<typeof QuizSchema>;

export const QuizListSchema = z.object({
    count: z.number().int(),
    next: z.string().nullable(),
    previous: z.string().nullable(),
    results: z.array(QuizSchema),
});

/** One line about a quiz, such as `Music quiz, easy, 5 questions`. */
export function quizFacts(quiz: Quiz): string {
    const kind = quiz.tags.length > 0 ? `${quiz.tags.map((tag) => tag.name).join(', ')} quiz` : 'Quiz';
    const questions = `${quiz.question_count} ${quiz.question_count === 1 ? 'question' : 'questions'}`;

    return `${kind}, ${difficultyLabel(quiz.difficulty).toLowerCase()}, ${questions}`;
}

/** How the player has done on a quiz, such as `Your best: 3 of 4`, or null when they have not played it. */
export function quizProgress(quiz: Quiz): string | null {
    const best = quiz.best_total_questions ? `Your best: ${quiz.best_correct_count ?? 0} of ${quiz.best_total_questions}` : null;

    if (quiz.has_attempt_in_progress) {
        return best ? `Not finished. ${best}` : 'Not finished';
    }

    return best;
}

const AttemptSummarySchema = z.object({
    id: z.number().int(),
    quiz: z.object({ id: z.number().int(), title: z.string() }),
    status: z.enum(['in_progress', 'completed', 'abandoned']),
    total_questions: z.number().int(),
    resolved_count: z.number().int(),
    started_at: z.string().datetime({ offset: true }),
    correct_count: z.number().int().nullable(),
    /** The code of the multiplayer game. An older backend does not send it. */
    game_code: z.string().nullish(),
});

/** `AttemptListItemSerializer`. */
export const AttemptListSchema = z.object({
    count: z.number().int(),
    results: z.array(AttemptSummarySchema),
});

export const ChoiceSchema = z.object({
    id: z.number().int(),
    text: z.string().nullable(),
    image_url: z.string().nullable(),
    /** Null for an image from before images were resized. */
    image_small_url: z.string().nullish(),
});

export type Choice = z.infer<typeof ChoiceSchema>;

const ReviewQuestionSchema = z.object({
    position: z.number().int(),
    text: z.string(),
    outcome: z.string(),
    selected_choice_id: z.number().int().nullable(),
    correct_choice_id: z.number().int().nullable(),
    choices: z.array(ChoiceSchema),
});

export type ReviewQuestion = z.infer<typeof ReviewQuestionSchema>;

/** `AttemptDetailSerializer`. `questions` is only there once the attempt is completed. */
export const AttemptSchema = AttemptSummarySchema.extend({
    questions: z.array(ReviewQuestionSchema).nullable(),
});

export type Attempt = z.infer<typeof AttemptSchema>;

/** `AttemptQuestionServedSerializer`. `question` is null when the attempt has just been completed. */
export const ServedQuestionSchema = z.object({
    position: z.number().int().nullable(),
    total_questions: z.number().int(),
    seconds_remaining: z.number().nullable(),
    served_at: z.string().nullish(),
    deadline_at: z.string().nullish(),
    question: z.object({ id: z.number().int(), text: z.string(), choices: z.array(ChoiceSchema) }).nullable(),
});

/** `AttemptAnswerResultSerializer`. */
export const AnswerResultSchema = z.object({ status: z.string(), result: z.enum(['recorded', 'timed_out']) });

/** `QuestionOfTheDaySerializer`. Public: it does not say which choice is right. */
export const DailyQuestionSchema = z.object({
    question: z.object({ id: z.number().int(), text: z.string(), choices: z.array(ChoiceSchema) }),
    quiz: QuizSchema,
});

export type DailyQuestionData = z.infer<typeof DailyQuestionSchema>;

/** `QuestionOfTheDayResultSerializer`. */
export const DailyResultSchema = z.object({ is_correct: z.boolean(), correct_choice_id: z.number().int() });

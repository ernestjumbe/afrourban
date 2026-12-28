import { djangoPublicGet } from '@/lib/api/django-client';

import { toPublicChoice } from './public-choice';
import { DailyQuestionSchema, type DailyQuestionData } from './schemas';

/** The question of the day, or null when there is none or Django cannot be reached. */
export async function getDailyQuestion(): Promise<DailyQuestionData | null> {
    const result = await djangoPublicGet('/quizzes/question-of-the-day/', DailyQuestionSchema);

    if (!result.ok) {
        return null;
    }

    const { question, quiz } = result.data;

    return {
        quiz,
        question: { ...question, choices: question.choices.map(toPublicChoice) },
    };
}

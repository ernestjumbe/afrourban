import { cache } from 'react';

import { djangoPublicGet } from '@/lib/api/django-client';
import type { ShareItem } from '@/lib/share/metadata';

import { quizFacts, QuizSchema, type Quiz } from './schemas';

/** What anyone may see of a quiz. The page and its tags share one request. */
export const getPublicQuiz = cache((quizId: number) => djangoPublicGet(`/quizzes/${quizId}/`, QuizSchema));

export function quizShare(quiz: Quiz): ShareItem {
    return { title: quiz.title, text: quizFacts(quiz), action: 'Play this quiz' };
}

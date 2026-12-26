import { FormMessage } from '@/components/account/form-message';
import { djangoGet } from '@/lib/api/django-client';
import type { TopicClass } from '@/lib/topics';

import { QuizCloth } from '../../_components/QuizCloth';
import { ReviewedQuestions } from '../../_components/ReviewedQuestions';
import { AttemptSchema } from '../../_lib/schemas';

/** The player's own cloth and answers after a game. Nobody else can load them. */
export async function GameReview({ attemptId, topic }: { attemptId: number; topic: TopicClass }) {
    const attempt = await djangoGet(`/quizzes/attempts/${attemptId}/`, AttemptSchema);

    if (!attempt.ok) {
        return <FormMessage status="error" message="We could not load your answers. Reload the page to try again." />;
    }

    const questions = attempt.data.questions ?? [];
    const right = questions.filter((question) => question.outcome === 'correct').length;

    return (
        <ReviewedQuestions questions={questions}>
            <p className="reading">Each right answer wove a patterned strip. Each miss stayed a plain one.</p>
            <QuizCloth
                strips={questions.map((question) => (question.outcome === 'correct' ? 'right' : 'missed'))}
                topic={topic}
                label={`Your finished cloth: ${right} patterned and ${questions.length - right} plain strips`}
            />
        </ReviewedQuestions>
    );
}

import Link from 'next/link';

import type { TopicClass } from '@/lib/topics';

import type { Attempt } from '../_lib/schemas';
import { QuizBookmarkButton } from './QuizBookmarkButton';
import { QuizCloth } from './QuizCloth';
import { ResultTitle } from './ResultTitle';
import { ReviewedQuestions } from './ReviewedQuestions';
import { StartQuizForm } from './StartQuizForm';

type QuizResultProps = {
    attempt: Attempt;
    topic: TopicClass;
    /** Null when it is not known, or the quiz cannot be bookmarked. Then there is no button. */
    isBookmarked: boolean | null;
};

/** A completed attempt: the finished cloth, the score and every question with its right answer. */
export function QuizResult({ attempt, topic, isBookmarked }: QuizResultProps) {
    const questions = attempt.questions ?? [];
    const total = attempt.total_questions;
    const score = attempt.correct_count ?? 0;
    const strips = questions.map((question) => (question.outcome === 'correct' ? ('right' as const) : ('missed' as const)));

    return (
        <div className="detail">
            <div className="quiz-play quiz-play--done">
                <section className="quiz-play__main">
                    <p className="quiz-play__status">
                        <span>{attempt.quiz.title}</span>
                    </p>
                    <ResultTitle attemptId={attempt.id}>
                        {score} of {total}. This cloth is yours.
                    </ResultTitle>
                    <p className="reading">
                        {score === total
                            ? 'Every right answer wove a patterned strip, and you got them all.'
                            : 'Each right answer wove a patterned strip. Each miss stayed a plain one.'}
                    </p>
                    <div className="empty-page__actions">
                        <StartQuizForm quizId={attempt.quiz.id} label="Play again" />
                        <Link href="/quizzes" className="btn btn-line">
                            Find another quiz
                        </Link>
                        {isBookmarked === null ? null : (
                            <QuizBookmarkButton quiz={{ ...attempt.quiz, isBookmarked }} refreshes />
                        )}
                    </div>
                </section>
                <QuizCloth strips={strips} topic={topic} label={`Your finished cloth: ${score} patterned and ${total - score} plain strips`} />
            </div>
            <ReviewedQuestions questions={questions} />
        </div>
    );
}

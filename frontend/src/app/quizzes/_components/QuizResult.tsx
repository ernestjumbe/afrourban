import Link from 'next/link';

import { publicMediaUrl } from '@/lib/api/media';
import { displayFontClass } from '@/lib/display-font';
import type { TopicClass } from '@/lib/topics';

import type { Attempt, ReviewQuestion } from '../_lib/schemas';
import { ChoiceLabel } from './ChoiceLabel';
import { QuizCloth } from './QuizCloth';
import { ResultTitle } from './ResultTitle';
import { StartQuizForm } from './StartQuizForm';

function ReviewedQuestion({ question }: { question: ReviewQuestion }) {
    return (
        <li>
            <h3 className={`heading-sm ${displayFontClass(question.text)}`}>{question.text}</h3>
            {question.outcome === 'timed_out' ? <p className="reading">You ran out of time.</p> : null}
            <ul className="answers">
                {question.choices.map((choice, index) => {
                    const isRight = choice.id === question.correct_choice_id;
                    const isPicked = choice.id === question.selected_choice_id;

                    return (
                        <li key={choice.id} className={`answer ${isRight ? 'is-right' : isPicked ? 'is-missed' : ''}`}>
                            <ChoiceLabel choice={{ ...choice, image_url: publicMediaUrl(choice.image_url) }} number={index + 1} />
                            {isRight || isPicked ? (
                                <small>{isRight ? (isPicked ? 'Your answer, right' : 'Right answer') : 'Your answer'}</small>
                            ) : null}
                        </li>
                    );
                })}
            </ul>
        </li>
    );
}

/** A completed attempt: the finished cloth, the score and every question with its right answer. */
export function QuizResult({ attempt, topic }: { attempt: Attempt; topic: TopicClass }) {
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
                    </div>
                </section>
                <QuizCloth strips={strips} topic={topic} label={`Your finished cloth: ${score} patterned and ${total - score} plain strips`} />
            </div>
            <section className="review">
                <h2 className="heading">Your answers</h2>
                <ol className="review__list">
                    {questions.map((question) => (
                        <ReviewedQuestion key={question.position} question={question} />
                    ))}
                </ol>
            </section>
        </div>
    );
}

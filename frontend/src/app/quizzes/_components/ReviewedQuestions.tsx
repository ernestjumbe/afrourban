import type { ReactNode } from 'react';

import { displayFontClass } from '@/lib/display-font';

import { toPublicQuestion } from '../_lib/public-choice';
import type { ReviewQuestion } from '../_lib/schemas';
import { ChoiceLabel } from './ChoiceLabel';
import { QuestionImage } from './QuestionImage';

function ReviewedQuestion({ question: reviewed }: { question: ReviewQuestion }) {
    const question = toPublicQuestion(reviewed);

    return (
        <li>
            <h3 className={`heading-sm ${displayFontClass(question.text)}`}>{question.text}</h3>
            {question.outcome === 'timed_out' ? <p className="reading">You ran out of time.</p> : null}
            <QuestionImage question={question} credit={question.image_credit} isLazy />
            <ul className="answers">
                {question.choices.map((choice, index) => {
                    const isRight = choice.id === question.correct_choice_id;
                    const isPicked = choice.id === question.selected_choice_id;

                    return (
                        <li key={choice.id} className={`answer ${isRight ? 'is-right' : isPicked ? 'is-missed' : ''}`}>
                            <ChoiceLabel choice={choice} number={index + 1} />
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

/** Every question of a completed attempt with the player's answer and the right one. Render it on the server. */
export function ReviewedQuestions({ questions, children }: { questions: ReviewQuestion[]; children?: ReactNode }) {
    return (
        <section className="review">
            <h2 className="heading">Your answers</h2>
            {children}
            <ol className="review__list">
                {questions.map((question) => (
                    <ReviewedQuestion key={question.position} question={question} />
                ))}
            </ol>
        </section>
    );
}

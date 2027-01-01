'use client';

import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';

import { displayFontClass } from '@/lib/display-font';
import { quizPattern, quizTopic } from '@/lib/topics';

import { checkDailyAnswerAction, type DailyAnswer } from '../actions';
import { registrationHref } from '../_lib/registration-link';
import type { DailyQuestionData } from '../_lib/schemas';
import { ChoiceLabel } from './ChoiceLabel';
import { QuestionImage } from './QuestionImage';

/**
 * One question anyone can answer without an account. There is a new one every day,
 * picked by staff or automatically. Only totals are kept: how often it was shown,
 * answered and followed by a new account.
 */
export function DailyQuestion({ data: { question, quiz } }: { data: DailyQuestionData }) {
    const [pickedId, setPickedId] = useState<number | null>(null);
    const [result, setResult] = useState<DailyAnswer | null>(null);
    const countedId = useRef<number | null>(null);
    const topic = quizTopic(quiz.tags);
    const correctId = result?.ok ? result.correctChoiceId : null;
    const correctText = question.choices.find((choice) => choice.id === correctId)?.text;

    useEffect(() => {
        // React runs effects twice in development.
        if (countedId.current === question.id) {
            return;
        }

        countedId.current = question.id;
        void fetch('/api/question-of-the-day/shown', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ questionId: question.id }),
            keepalive: true,
        }).catch(() => undefined);
    }, [question.id]);

    const answer = async (choiceId: number) => {
        // After a failure the same visitor may try again.
        if (pickedId !== null) {
            return;
        }

        setPickedId(choiceId);
        setResult(null);

        let checked: DailyAnswer;

        try {
            checked = await checkDailyAnswerAction(question.id, choiceId);
        } catch {
            checked = { ok: false, message: 'We could not reach the site. Check your connection and try again.' };
        }

        setResult(checked);

        if (!checked.ok) {
            setPickedId(null);
        }
    };

    return (
        <section className={`daily bleed ${topic}`} aria-labelledby="daily-title">
            <div aria-hidden="true" className={`daily__pattern ${quizPattern(topic)}`} />
            <div className="daily__body">
                <div>
                    <p className="daily__label">Question of the day</p>
                    <h2 className={`heading ${displayFontClass(question.text)}`} id="daily-title">
                        {question.text}
                    </h2>
                    <QuestionImage question={question} credit={result?.ok ? result.imageCredit : null} />
                </div>
                <div className="answers">
                    {question.choices.map((choice, index) => {
                        const isRight = choice.id === correctId;
                        const isMissed = correctId !== null && choice.id === pickedId && !isRight;

                        return (
                            <button
                                key={choice.id}
                                type="button"
                                // Not `disabled`: that would drop keyboard focus while the answer is checked.
                                aria-disabled={pickedId !== null}
                                aria-pressed={choice.id === pickedId}
                                onClick={() => void answer(choice.id)}
                                className={`answer ${isRight ? 'is-right' : isMissed ? 'is-missed' : ''}`}
                            >
                                <ChoiceLabel choice={choice} number={index + 1} />
                                {isRight || isMissed ? (
                                    <small>{isMissed ? 'Your answer' : choice.id === pickedId ? 'Your answer, right' : 'Right answer'}</small>
                                ) : null}
                            </button>
                        );
                    })}
                </div>
                <div className="daily__result" role="status">
                    {result?.ok ? (
                        <>
                            <p>
                                {result.isCorrect ? 'That is right.' : 'Not this time.'}
                                {!result.isCorrect && correctText ? ` The answer is ${correctText}.` : ''}
                            </p>
                            <p>There are more like it in “{quiz.title}”.</p>
                            <Link href={registrationHref(question.id)} className="btn btn-on-topic">
                                Create an account to keep playing
                            </Link>
                        </>
                    ) : result ? (
                        <p>{result.message}</p>
                    ) : null}
                </div>
            </div>
        </section>
    );
}

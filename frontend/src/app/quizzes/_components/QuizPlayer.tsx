'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';

import { FormMessage } from '@/components/account/form-message';
import { displayFontClass } from '@/lib/display-font';
import type { TopicClass } from '@/lib/topics';

import { answerQuestionAction, nextQuestionAction, type PlayStep } from '../actions';
import { markFinished } from '../_lib/just-finished';
import { ChoiceLabel } from './ChoiceLabel';
import { QuizCloth, type Strip } from './QuizCloth';

/** Django accepts answers for 2 seconds past the deadline and only then moves on. */
const GRACE_MS = 2500;
/** From here on the countdown stands out. */
const LOW_SECONDS = 5;
const CONNECTION_MESSAGE = 'We could not reach the site. Check your connection and try again.';

type Question = Extract<PlayStep, { kind: 'question' }>;

type CountdownProps = {
    seconds: number;
    /** Seconds the question started with, for the bar. */
    limit: number;
    onTimeUp: () => void;
};

/** Counts down to zero as a number and a bar, then calls `onTimeUp`. */
function Countdown({ seconds, limit, onTimeUp }: CountdownProps) {
    const [left, setLeft] = useState(seconds);
    const isLow = left <= LOW_SECONDS;

    useEffect(() => {
        const end = Date.now() + seconds * 1000;
        // Read the clock each time: browsers slow down timers in background tabs.
        const tick = setInterval(() => setLeft(Math.max(0, Math.ceil((end - Date.now()) / 1000))), 250);
        const timeUp = setTimeout(onTimeUp, seconds * 1000);

        return () => {
            clearInterval(tick);
            clearTimeout(timeUp);
        };
    }, [seconds, onTimeUp]);

    return (
        <>
            <span role="timer" className={`quiz-play__time ${isLow ? 'is-low' : ''}`}>
                {left === 0 ? 'Time is up' : `${left} ${left === 1 ? 'second' : 'seconds'} left`}
            </span>
            <span aria-hidden="true" className={`quiz-play__bar ${isLow ? 'is-low' : ''}`}>
                <span style={{ transform: `scaleX(${limit > 0 ? left / limit : 0})` }} />
            </span>
            <span aria-live="polite" className="sr-only">
                {seconds > 10 && left <= 10 && left > 0 ? '10 seconds left' : ''}
            </span>
        </>
    );
}

type QuizPlayerProps = {
    attemptId: number;
    quizId: number;
    title: string;
    total: number;
    topic: TopicClass;
};

/**
 * Plays an attempt one question at a time. When the time runs out it stops and
 * says so; the next question, and its clock, wait for the player. Results show
 * once every question is done.
 */
export function QuizPlayer({ attemptId, quizId, title, total, topic }: QuizPlayerProps) {
    const router = useRouter();
    const headingRef = useRef<HTMLHeadingElement>(null);
    const busyRef = useRef(false);
    const timeUpAtRef = useRef(0);
    const [question, setQuestion] = useState<Question | null>(null);
    const [pickedId, setPickedId] = useState<number | null>(null);
    const [isOver, setIsOver] = useState(false);
    const [isTimeUp, setIsTimeUp] = useState(false);
    const [isWaiting, setIsWaiting] = useState(false);
    const [error, setError] = useState('');
    /** Counts the questions received, so each one gets a fresh countdown. */
    const [turn, setTurn] = useState(0);

    const run = useCallback(
        async (step: () => Promise<PlayStep>) => {
            // An answer and the countdown can end at the same moment; the first one wins.
            if (busyRef.current) {
                return;
            }

            busyRef.current = true;
            let next: PlayStep;

            try {
                next = await step();
            } catch {
                next = { kind: 'error', message: CONNECTION_MESSAGE };
            }

            busyRef.current = false;
            setPickedId(null);
            setIsWaiting(false);

            if (next.kind === 'error') {
                setError(next.message);
                return;
            }

            setError('');

            if (next.kind === 'over') {
                markFinished(attemptId);
                setIsOver(true);
                router.refresh();
                return;
            }

            if (next.kind === 'late') {
                setIsTimeUp(true);
                return;
            }

            setIsTimeUp(false);
            setQuestion(next);
            setTurn((value) => value + 1);
        },
        [attemptId, router],
    );

    const loadQuestion = useCallback(() => void run(() => nextQuestionAction(attemptId)), [attemptId, run]);

    const stopQuestion = useCallback(() => {
        // An answer is on its way. Django decides whether it was in time.
        if (busyRef.current) {
            return;
        }

        timeUpAtRef.current = Date.now();
        setIsTimeUp(true);
    }, []);

    const moveOn = () => {
        if (busyRef.current) {
            return;
        }

        setIsWaiting(true);
        void run(async () => {
            const grace = timeUpAtRef.current + GRACE_MS - Date.now();

            if (grace > 0) {
                await new Promise((resolve) => setTimeout(resolve, grace));
            }

            return nextQuestionAction(attemptId);
        });
    };

    // Asking for a question starts its timer, so it happens here and not while the page renders.
    useEffect(() => {
        const start = setTimeout(loadQuestion);

        return () => clearTimeout(start);
    }, [loadQuestion]);

    // A new question, or the end of its time, replaces what was there, so move focus to it.
    useEffect(() => {
        headingRef.current?.focus();
    }, [question?.id, isTimeUp]);

    const answer = (choiceId: number) => {
        if (!question || busyRef.current) {
            return;
        }

        setPickedId(choiceId);
        void run(() => answerQuestionAction(attemptId, question.id, choiceId));
    };

    const isLast = question?.position === total;
    const answered = isOver ? total : question ? question.position - 1 : 0;
    const strips = Array.from({ length: total }, (_, index): Strip => (index < answered ? 'answered' : 'open'));

    return (
        <div className="quiz-play">
            <section className="quiz-play__main">
                <p className="quiz-play__status">
                    <span>{question ? `Question ${question.position} of ${question.total}` : title}</span>
                    {isTimeUp && !isOver ? (
                        <span className="quiz-play__time is-low">Time is up</span>
                    ) : question && !isOver && !error ? (
                        <Countdown key={turn} seconds={question.secondsLeft} limit={question.timeLimit} onTimeUp={stopQuestion} />
                    ) : null}
                </p>
                {isOver ? (
                    <h1 className="heading">Finishing your cloth…</h1>
                ) : question && isTimeUp ? (
                    <>
                        <h1 ref={headingRef} tabIndex={-1} className="heading">
                            Time ran out on this question
                        </h1>
                        <p className="reading">
                            “{question.text}” counts as a miss. You see the right answer when you finish.
                            {isLast ? '' : ' Take a break if you like: the next clock starts when you go on.'}
                        </p>
                    </>
                ) : question ? (
                    <>
                        <h1 ref={headingRef} tabIndex={-1} className={`heading ${displayFontClass(question.text)}`}>
                            {question.text}
                        </h1>
                        <div className="answers">
                            {question.choices.map((choice, index) => (
                                <button
                                    key={choice.id}
                                    type="button"
                                    // Not `disabled`: that would drop keyboard focus while the answer is sent.
                                    aria-disabled={pickedId !== null}
                                    aria-pressed={choice.id === pickedId}
                                    onClick={() => answer(choice.id)}
                                    className="answer"
                                >
                                    <ChoiceLabel choice={choice} number={index + 1} />
                                </button>
                            ))}
                        </div>
                    </>
                ) : (
                    <h1 className="heading">{error ? title : 'Getting your question…'}</h1>
                )}
                <FormMessage status="error" message={error} />
                <div className="empty-page__actions">
                    {error ? (
                        <button type="button" onClick={loadQuestion} className="btn">
                            Try again
                        </button>
                    ) : isTimeUp && !isOver ? (
                        <button type="button" onClick={moveOn} aria-disabled={isWaiting} className="btn">
                            {isWaiting ? 'One moment…' : isLast ? 'See your result' : 'Next question'}
                        </button>
                    ) : null}
                    <Link href={`/quizzes/${quizId}`} className="btn btn-line">
                        Leave quiz
                    </Link>
                </div>
                {isTimeUp ? null : (
                    <p className="reading">You see which answers were right when you finish. If you leave, the clock on this question keeps running.</p>
                )}
            </section>
            <QuizCloth strips={strips} topic={topic} label={`Your cloth so far: ${answered} of ${total} strips woven`} />
        </div>
    );
}

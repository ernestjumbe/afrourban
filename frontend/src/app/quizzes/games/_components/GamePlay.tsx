'use client';

import { useEffect, useRef, useState } from 'react';

import { FormMessage } from '@/components/account/form-message';
import { displayFontClass } from '@/lib/display-font';
import type { TopicClass } from '@/lib/topics';

import { ChoiceLabel } from '../../_components/ChoiceLabel';
import { Clock, useSecondsLeft } from '../../_components/Countdown';
import { QuestionImage } from '../../_components/QuestionImage';
import { QuizCloth, type Strip } from '../../_components/QuizCloth';
import type { RunGameAction } from '../_lib/action-result';
import type { GameState } from '../_lib/schemas';
import { answerGameAction } from '../actions';
import { LeaveGame } from './LeaveGame';

const NAMES = new Intl.ListFormat('en-GB', { type: 'conjunction' });
/** More names than this would push the question away on a phone. */
const MAX_NAMES = 2;
/** The game went on, or the answer was already in. The next state shows it, so no message is needed. */
const MOVED_ON = ['not_current_question', 'already_answered'];

const startSeconds = (state: GameState) => Math.ceil((state.phase_ends_in_ms ?? 0) / 1000);

type PhaseProps = { state: GameState; endsAt: number | null };

function NextQuestion({ state, endsAt }: PhaseProps) {
    const [initial] = useState(() => startSeconds(state));
    const left = useSecondsLeft(endsAt, initial);
    const which = state.position === 1 ? 'First' : state.position === state.total_questions ? 'Last' : 'Next';

    return (
        <>
            <p className="quiz-play__status">
                <span>
                    Question {state.position} of {state.total_questions}
                </span>
            </p>
            <h1 className="heading">
                {left > 0 ? `${which} question in ${left} ${left === 1 ? 'second' : 'seconds'}` : `${which} question is coming`}
            </h1>
        </>
    );
}

/** How far the others are, in one line. It never says what they chose. */
function Progress({ state }: { state: GameState }) {
    const others = state.players.filter((player) => player.id !== state.me.player_id);
    const away = others.filter((player) => player.is_away && !player.has_answered);
    const waiting = others.filter((player) => !player.has_answered && !player.is_away).map((player) => player.name);

    if (state.me.has_answered) {
        const forWhom = waiting.length > MAX_NAMES ? `${waiting.length} others` : NAMES.format(waiting);

        return (
            <p role="status" className="reading">
                Your answer is in. {waiting.length > 0 ? `Waiting for ${forWhom}.` : 'Everyone has answered.'}
            </p>
        );
    }

    if (others.length === 0) {
        return null;
    }

    const answered = others.filter((player) => player.has_answered).length;

    return (
        <p className="reading">
            {answered} of {others.length} {others.length === 1 ? 'other has' : 'others have'} answered.
            {away.length > 0 ? ` ${away.length} ${away.length === 1 ? 'is' : 'are'} away.` : ''}
        </p>
    );
}

function OpenQuestion({ state, endsAt, run }: PhaseProps & { run: RunGameAction }) {
    const headingRef = useRef<HTMLHeadingElement>(null);
    const [initial] = useState(() => startSeconds(state));
    const [pickedId, setPickedId] = useState<number | null>(null);
    const [error, setError] = useState('');
    const left = useSecondsLeft(endsAt, initial);
    const { question, me } = state;
    const chosenId = me.selected_choice_id ?? pickedId;
    const isLocked = me.has_answered || pickedId !== null || left === 0;

    // Each question is a new component, so this runs once for each. Other players never move the focus.
    useEffect(() => {
        headingRef.current?.focus();
    }, []);

    if (!question) {
        return null;
    }

    const answer = async (choiceId: number) => {
        if (isLocked) {
            return;
        }

        setPickedId(choiceId);
        setError('');

        const result = await run(() => answerGameAction(state.code, question.id, choiceId));

        if (!result.ok) {
            setPickedId(null);
            setError(MOVED_ON.includes(result.code ?? '') ? '' : result.message);
        }
    };

    return (
        <>
            <p className="quiz-play__status">
                <span>
                    Question {state.position} of {state.total_questions}
                </span>
                <Clock left={left} limit={question.time_limit_seconds} initial={initial} />
            </p>
            <h1 ref={headingRef} tabIndex={-1} className={`heading ${displayFontClass(question.text)}`}>
                {question.text}
            </h1>
            <QuestionImage key={question.id} question={question} clock={{ endsAt, limit: question.time_limit_seconds }} />
            <div className="answers">
                {question.choices.map((choice, index) => (
                    <button
                        key={choice.id}
                        type="button"
                        // Not `disabled`: that would drop keyboard focus.
                        aria-disabled={isLocked}
                        aria-pressed={choice.id === chosenId}
                        onClick={() => void answer(choice.id)}
                        className="answer game-answer"
                    >
                        <ChoiceLabel choice={choice} number={index + 1} />
                        {choice.id === me.selected_choice_id ? <small>Your answer</small> : null}
                    </button>
                ))}
            </div>
            <FormMessage status="error" message={error} />
            <Progress state={state} />
        </>
    );
}

type GamePlayProps = PhaseProps & { topic: TopicClass; run: RunGameAction };

/** Everyone sees the same question at the same time. The next clock starts by itself, unlike in a solo quiz. */
export function GamePlay({ state, endsAt, topic, run }: GamePlayProps) {
    const position = state.position ?? 1;
    const total = state.total_questions;
    const done = position - 1 + (state.phase === 'question' && state.me.has_answered ? 1 : 0);
    const strips = Array.from({ length: total }, (_, index): Strip => (index < done ? 'answered' : 'open'));

    return (
        <div className="quiz-play">
            <section className="quiz-play__main">
                {state.phase === 'question' ? (
                    <OpenQuestion key={position} state={state} endsAt={endsAt} run={run} />
                ) : (
                    <NextQuestion key={position} state={state} endsAt={endsAt} />
                )}
                <p className="reading">You see which answers were right when the game ends.</p>
                <LeaveGame
                    code={state.code}
                    quizId={state.quiz.id}
                    run={run}
                    body="You cannot come back to this game, and you do not get a score. The others play on."
                />
            </section>
            <QuizCloth strips={strips} topic={topic} label={`The cloth so far: ${done} of ${total} strips woven`} />
        </div>
    );
}

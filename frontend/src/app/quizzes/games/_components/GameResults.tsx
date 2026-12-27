'use client';

import { useEffect, useRef, type ReactNode } from 'react';
import Link from 'next/link';

import { displayFontClass } from '@/lib/display-font';
import type { TopicClass } from '@/lib/topics';

import type { LoadInTurn, RunGameAction } from '../_lib/action-result';
import { answerTime, isWinner, placeLabel } from '../_lib/ranking';
import type { GameResult, GameState } from '../_lib/schemas';
import { FollowPlayers } from './FollowPlayers';
import { ReportNames } from './ReportName';

function myTitle(results: GameResult[], myId: number): string {
    const place = results.find((result) => result.player_id === myId)?.place;

    if (!place) {
        return 'The results';
    }

    if (!results.some(isWinner)) {
        return 'Nobody got one right';
    }

    if (results.filter((result) => result.place === place).length > 1) {
        return `You share ${placeLabel(place)} place`;
    }

    return place === 1 ? 'You won' : `You came ${placeLabel(place)}`;
}

type GameResultsProps = {
    state: GameState;
    topic: TopicClass;
    run: RunGameAction;
    load: LoadInTurn;
    /** The game ended while the page was open, so the heading takes the focus and is read out. */
    hasJustEnded: boolean;
    /** The player's own cloth and answers, drawn on the server. Null until they have arrived. */
    review: ReactNode;
    /** The image to share. */
    story: ReactNode;
};

/** The ranking for everyone, and below it the player's own answers. */
export function GameResults({ state, topic, run, load, hasJustEnded, review, story }: GameResultsProps) {
    const headingRef = useRef<HTMLHeadingElement>(null);
    const results = state.results ?? [];
    const myId = state.me.player_id;
    const reportable = state.players.filter((player) => player.can_be_reported);

    useEffect(() => {
        if (hasJustEnded) {
            window.scrollTo(0, 0);
            headingRef.current?.focus({ preventScroll: true });
        }
    }, [hasJustEnded]);

    return (
        <div className="detail">
            <section className="game-results">
                <div className="game-results__main">
                    <div className="game-results__title">
                        <h1 ref={headingRef} tabIndex={-1} className="title">
                            {myTitle(results, myId)}
                        </h1>
                        <p className={`heading-sm ${displayFontClass(state.quiz.title)}`}>{state.quiz.title}</p>
                    </div>
                    <ol aria-label="Ranking" className="game-ranking">
                        {results.map((result) => (
                            <li key={result.player_id} className={`game-rank ${isWinner(result) ? 'is-winner' : ''} ${topic}`}>
                                <span className="game-rank__place">{result.place ? placeLabel(result.place) : '–'}</span>
                                <span className="game-rank__player">
                                    <span className={`game-rank__name ${displayFontClass(result.name)}`}>{result.name}</span>
                                    {result.player_id === myId ? <span> You</span> : null}
                                </span>
                                {result.has_left || result.correct_count === null ? (
                                    <span className="game-rank__score">Left the game</span>
                                ) : (
                                    <span className="game-rank__score">
                                        <strong>
                                            {result.correct_count} of {state.total_questions} right
                                        </strong>
                                        {result.answer_time_ms === null ? null : <span>in {answerTime(result.answer_time_ms)}</span>}
                                    </span>
                                )}
                            </li>
                        ))}
                    </ol>
                    <p className="reading">The most right answers win. When two players have the same number, the faster one is ahead.</p>
                    {/* After the review, like the story: the page may still be asking for it. */}
                    {review ? <FollowPlayers results={results} load={load} /> : null}
                </div>
                {story}
                <div className="game-results__actions">
                    <Link href={`/quizzes/${state.quiz.id}`} className="btn btn-line">
                        Back to the quiz
                    </Link>
                    {reportable.length > 0 ? <ReportNames code={state.code} players={reportable} run={run} /> : null}
                </div>
            </section>
            {review ?? <p className="reading">Getting your answers…</p>}
        </div>
    );
}

'use client';

import { useEffect, useRef, useState, type ReactNode } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';

import { EmptyPage } from '@/components/empty-page';
import { quizTopic } from '@/lib/topics';

import type { GameState } from '../_lib/schemas';
import { useGameSync } from '../_lib/use-game-sync';
import { GameLobby } from './GameLobby';
import { GamePlay } from './GamePlay';
import { GameResults } from './GameResults';
import { StoryShare } from './StoryShare';

const CLOSED_TEXTS: Record<string, string> = {
    host_left: 'The host left, so this game is closed.',
    everyone_left: 'Everyone left, so this game is closed.',
    replaced: 'The host opened another game, so this one is closed. Ask them for the new link.',
    expired: 'Nobody played for a while, so this game is closed.',
};

type GameRoomProps = {
    initial: GameState;
    /** The player's own answers. The server sends them once the game has finished. */
    review: ReactNode;
};

/** One game from the lobby to the results. It shows the part that fits the phase and keeps itself up to date. */
export function GameRoom({ initial, review }: GameRoomProps) {
    const router = useRouter();
    const { state, endsAt, isReconnecting, run, load } = useGameSync(initial);
    const [startedFinished] = useState(initial.phase === 'finished');
    const hasRefreshed = useRef(false);
    const topic = quizTopic(state.quiz.tags.map((tag) => tag.name));
    const needsReview = state.phase === 'finished' && !review;

    // Right answers come from the server, and only after the end.
    useEffect(() => {
        if (needsReview && !hasRefreshed.current) {
            hasRefreshed.current = true;
            router.refresh();
        }
    }, [needsReview, router]);

    if (state.phase === 'closed') {
        const body =
            state.closed_reason === 'replaced' && state.me.is_host
                ? 'You opened another game, so this one is closed.'
                : (CLOSED_TEXTS[state.closed_reason] ?? 'This game is closed.');

        return (
            <div role="status">
                <EmptyPage title={state.quiz.title} body={body}>
                    <Link href={`/quizzes/${state.quiz.id}`} className="btn">
                        Back to the quiz
                    </Link>
                </EmptyPage>
            </div>
        );
    }

    return (
        <>
            <p role="status" className="game-connection">
                {isReconnecting ? 'Reconnecting…' : ''}
            </p>
            {state.phase === 'lobby' ? (
                <GameLobby state={state} topic={topic} run={run} load={load} />
            ) : state.phase === 'finished' ? (
                <GameResults
                    state={state}
                    topic={topic}
                    run={run}
                    load={load}
                    hasJustEnded={!startedFinished}
                    review={review}
                    // After the review, never at the same time: two requests at once can sign the player out.
                    story={review ? <StoryShare state={state} send={load} /> : null}
                />
            ) : (
                <GamePlay state={state} endsAt={endsAt} topic={topic} run={run} />
            )}
        </>
    );
}

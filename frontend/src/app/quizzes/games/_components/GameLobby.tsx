'use client';

import { useState } from 'react';

import { FormMessage } from '@/components/account/form-message';
import { displayFontClass } from '@/lib/display-font';
import type { TopicClass } from '@/lib/topics';

import type { LoadInTurn, RunGameAction } from '../_lib/action-result';
import type { GamePlayer, GameState } from '../_lib/schemas';
import { removePlayerAction, startGameAction } from '../actions';
import { ActionButton } from './ActionButton';
import { InviteFollowers } from './InviteFollowers';
import { InviteLinks } from './InviteLinks';
import { LeaveGame } from './LeaveGame';
import { REPORT_TEXT, ReportName } from './ReportName';

const MIN_PLAYERS = 2;
const NAMES = new Intl.ListFormat('en-GB', { type: 'conjunction' });

type LobbyProps = { state: GameState; topic: TopicClass; run: RunGameAction };

/** `Host, you, away`: everything to know about a player, in words. */
function playerNote(player: GamePlayer, myId: number): string {
    return [player.is_host && 'Host', player.id === myId && 'You', player.is_away && 'Away'].filter(Boolean).join(', ');
}

/** One player's strip. The host gets a button that opens what they can do about this player. */
function Seat({ player, state, topic, run }: LobbyProps & { player: GamePlayer }) {
    const [isOpen, setIsOpen] = useState(false);
    const panelId = `manage-${player.id}`;
    const note = playerNote(player, state.me.player_id);

    return (
        <li className="game-seat">
            <div className={`game-seat__strip game-seat__strip--taken ${topic}`}>
                <span className={`game-seat__name ${displayFontClass(player.name)}`}>{player.name}</span>
                {note ? <span>{note}</span> : null}
                {state.me.is_host && player.id !== state.me.player_id ? (
                    <button
                        type="button"
                        aria-expanded={isOpen}
                        aria-controls={isOpen ? panelId : undefined}
                        onClick={() => setIsOpen(!isOpen)}
                        className="btn btn-on-topic-line game-seat__manage"
                    >
                        {isOpen ? 'Close' : 'Manage'}
                        <span className="sr-only"> {player.name}</span>
                    </button>
                ) : null}
            </div>
            {isOpen ? (
                <div id={panelId} className="game-seat__panel">
                    <p className="reading">A player you remove leaves now and cannot join this game again.</p>
                    <ActionButton
                        label="Remove from the game"
                        about={player.name}
                        onPress={() => run(() => removePlayerAction(state.code, player.id))}
                    />
                    {player.can_be_reported ? (
                        <>
                            <p className="reading">{REPORT_TEXT}</p>
                            <ReportName code={state.code} player={player} run={run} />
                        </>
                    ) : null}
                </div>
            ) : null}
        </li>
    );
}

/** Six strips of a cloth. A player fills one, and bare threads are free. */
function Seats(props: LobbyProps) {
    const { max_players: places, players } = props.state;
    const seats = Array.from({ length: places }, (_, index) => players.find((player) => player.seat === index + 1));

    return (
        <ol className="game-seats">
            {seats.map((player, index) =>
                player ? (
                    <Seat key={player.id} player={player} {...props} />
                ) : (
                    <li key={`free-${index}`} className="game-seat">
                        <div className="game-seat__strip game-seat__strip--free threads">
                            <span>Free place</span>
                        </div>
                    </li>
                ),
            )}
        </ol>
    );
}

function StartGame({ state, run }: Omit<LobbyProps, 'topic'>) {
    const [isPending, setIsPending] = useState(false);
    const [error, setError] = useState('');
    const others = state.players.filter((player) => player.id !== state.me.player_id);
    const isAlone = state.players.length < MIN_PLAYERS;

    const start = async () => {
        setIsPending(true);
        setError('');

        const result = await run(() => startGameAction(state.code));

        setIsPending(false);
        setError(result.ok ? '' : result.message);
    };

    return (
        <div className="game-start">
            <button type="button" onClick={() => void start()} disabled={isAlone || isPending} aria-describedby="game-start-note" className="btn">
                {isPending ? 'Starting…' : 'Start the quiz'}
            </button>
            {others.length > 0 ? (
                // On a phone the players' strips are further down. Beside them, this would say it twice.
                <p className="reading game-start__here">In the game with you: {NAMES.format(others.map((player) => player.name))}.</p>
            ) : null}
            <p id="game-start-note" className="reading">
                {isAlone
                    ? 'You need at least one more player to start.'
                    : 'Start when everyone is here. Nobody can join after that.'}
            </p>
            <FormMessage status="error" message={error} />
        </div>
    );
}

/** Before the game: the code to invite people with, who is here, and the host's start button. */
export function GameLobby({ state, topic, run, load }: LobbyProps & { load: LoadInTurn }) {
    const { is_host: isHost, player_id: myId } = state.me;
    const myName = state.players.find((player) => player.id === myId)?.name;
    const isFull = state.players.length >= state.max_players;
    const names = state.players.map((player) => player.name).join(', ');

    return (
        <div className="game-lobby">
            <section className="game-lobby__main">
                <h1 className={`title ${displayFontClass(state.quiz.title)}`}>{state.quiz.title}</h1>
                {isHost ? null : <p className="heading-sm">Waiting for the host to start.</p>}
                <div>
                    <h2 className="game-code__label">Game code</h2>
                    <p className="game-code">{state.code}</p>
                </div>
                {isFull ? (
                    <p className="reading">The game is full.</p>
                ) : (
                    <InviteLinks code={state.code} quizTitle={state.quiz.title} />
                )}
                {/* The start button comes before the followers, so that their list never pushes it away. */}
                {isHost ? <StartGame state={state} run={run} /> : null}
                {isHost && !isFull ? <InviteFollowers code={state.code} load={load} /> : null}
            </section>
            <section className="game-lobby__players">
                <h2 className="heading">
                    {state.players.length} of {state.max_players} players
                </h2>
                <p aria-live="polite" className="sr-only">
                    In the game: {names}
                </p>
                <Seats state={state} topic={topic} run={run} />
                <p className="reading">
                    You play as {myName}. Everyone in this game sees your name and score, and can share them in an image.
                </p>
                <LeaveGame
                    code={state.code}
                    quizId={state.quiz.id}
                    run={run}
                    body={
                        isHost
                            ? 'You are the host, so this closes the game for everyone.'
                            : 'You can join again with the same link until the game starts.'
                    }
                />
            </section>
        </div>
    );
}

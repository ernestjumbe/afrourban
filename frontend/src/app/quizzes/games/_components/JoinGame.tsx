import type { ReactNode } from 'react';
import Link from 'next/link';

import { ListIntro } from '@/components/list-page';

import { gamePath } from '../_lib/game-code';
import type { GamePreview } from '../_lib/schemas';
import { joinGameAction } from '../actions';
import { GameForm } from './GameForm';

/** Why this person cannot join, or null when they can. */
function refusal(game: GamePreview): string | null {
    if (game.my_status === 'removed') {
        return 'The host took you out of this game, so you cannot join it again.';
    }

    if (game.my_status === 'left' && game.status !== 'lobby') {
        return 'You left this game, so you cannot come back to it and it has no score for you.';
    }

    if (game.can_join) {
        return null;
    }

    if (game.status === 'playing') {
        return 'This game has started, so you cannot join it any more.';
    }

    return game.status === 'lobby' ? `This game is full. It has room for ${game.max_players} players.` : 'This game is over.';
}

/** The page of a game for someone who is not in it. Opening the link never joins by itself. */
export function JoinGame({ game }: { game: GamePreview }) {
    const problem = refusal(game);

    if (problem) {
        return (
            <GameIntro title={game.quiz.title} body={problem}>
                <Link href={`/quizzes/${game.quiz.id}`} className="btn">
                    See the quiz
                </Link>
                <Link href="/quizzes/join" className="btn btn-line">
                    Join another game
                </Link>
            </GameIntro>
        );
    }

    const questions = `${game.quiz.question_count} ${game.quiz.question_count === 1 ? 'question' : 'questions'}`;
    const here = game.player_count ?? 0;
    const players = `${here} ${here === 1 ? 'player is' : 'players are'} here, and there is room for ${game.max_players - here} more`;

    return (
        <div className="list-page">
            <ListIntro title={game.quiz.title} body={`${game.host_name ?? 'Someone'} invites you to play. It has ${questions}. ${players}.`}>
                <p className="reading">
                    {game.my_name ? `You play as ${game.my_name}.` : 'You will be shown as Player and a number.'} Everyone in this game
                    sees your name and score, and can share them in an image.
                </p>
                <GameForm action={joinGameAction} label="Join" pendingLabel="Joining…" name="code" value={game.code} />
            </ListIntro>
        </div>
    );
}

function GameIntro({ title, body, children }: { title: string; body: string; children: ReactNode }) {
    return (
        <div className="list-page">
            <ListIntro title={title} body={body}>
                <div className="empty-page__actions">{children}</div>
            </ListIntro>
        </div>
    );
}

/** For visitors who are not signed in. It names neither the quiz nor the host. */
export function SignedOutGame({ code }: { code: string }) {
    return (
        <div className="list-page">
            <ListIntro title="Join a game" body="Someone invited you to play a quiz together.">
                <div className="empty-page__actions">
                    <Link href={`/login?callbackUrl=${encodeURIComponent(gamePath(code))}`} className="btn">
                        Log in to join
                    </Link>
                    <Link href="/registration" className="btn btn-line">
                        Create an account
                    </Link>
                </div>
                <p className="reading">No account yet? Create one, then open this link again.</p>
            </ListIntro>
        </div>
    );
}

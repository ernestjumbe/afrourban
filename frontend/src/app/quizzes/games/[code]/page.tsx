import { notFound } from 'next/navigation';

import { FormMessage } from '@/components/account/form-message';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { pageMetadata } from '@/lib/share/metadata';
import { quizTopic } from '@/lib/topics';

import { GameReview } from '../_components/GameReview';
import { GameRoom } from '../_components/GameRoom';
import { JoinGame, SignedOutGame } from '../_components/JoinGame';
import { parseGameCode } from '../_lib/game-code';
import { toPublicState } from '../_lib/public-state';
import { GameViewSchema } from '../_lib/schemas';

/** General on purpose: apps read shared links without signing in, so the tags name neither the quiz nor the host. */
export const metadata = pageMetadata('quiz-game', { robots: { index: false } });

/** `/quizzes/games/[code]`: one address for joining, the lobby, playing and the results. */
export default async function GamePage({ params }: { params: Promise<{ code: string }> }) {
    const code = parseGameCode((await params).code);

    if (!code) {
        notFound();
    }

    if (!(await readAccessToken())) {
        return <SignedOutGame code={code} />;
    }

    const game = await djangoGet(`/quizzes/games/${code}/`, GameViewSchema);

    if (!game.ok) {
        if (game.status === 404) {
            notFound();
        }

        return <FormMessage status="error" message={game.message} />;
    }

    if (game.data.view === 'preview') {
        return <JoinGame game={game.data} />;
    }

    const { phase, me, quiz } = game.data;
    const review =
        phase === 'finished' && me.attempt_id ? (
            <GameReview attemptId={me.attempt_id} topic={quizTopic(quiz.tags.map((tag) => tag.name))} />
        ) : null;

    return <GameRoom key={code} initial={toPublicState(game.data)} review={review} />;
}

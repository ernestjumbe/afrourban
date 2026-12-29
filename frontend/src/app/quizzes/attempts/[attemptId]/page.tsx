import Link from 'next/link';
import { notFound, redirect } from 'next/navigation';

import { EmptyPage } from '@/components/empty-page';
import { FormMessage } from '@/components/account/form-message';
import { ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { BookmarkResultSchema } from '@/lib/bookmarks';
import { parseId } from '@/lib/parse-id';
import { pageMetadata } from '@/lib/share/metadata';
import { quizTopic } from '@/lib/topics';

import { QuizPlayer } from '../../_components/QuizPlayer';
import { QuizResult } from '../../_components/QuizResult';
import { AttemptSchema, QuizSchema } from '../../_lib/schemas';
import { gamePath } from '../../games/_lib/game-code';

export const metadata = pageMetadata('quiz-attempt', { robots: { index: false } });

/** `/quizzes/attempts/[attemptId]`: play an attempt, or see how it ended. Only its player can open it. */
export default async function AttemptPage({ params }: { params: Promise<{ attemptId: string }> }) {
    const attemptId = parseId((await params).attemptId);

    if (!attemptId) {
        notFound();
    }

    if (!(await readAccessToken())) {
        return <ListSignIn title="Quiz" body="Log in to carry on with your quiz." path={`/quizzes/attempts/${attemptId}`} />;
    }

    const attempt = await djangoGet(`/quizzes/attempts/${attemptId}/`, AttemptSchema);

    if (!attempt.ok) {
        if (attempt.status === 404) {
            notFound();
        }

        return <FormMessage status="error" message={attempt.message} />;
    }

    const { quiz, status, total_questions: total, game_code: gameCode } = attempt.data;

    // A game's attempt is played, and shown, with the others.
    if (gameCode) {
        redirect(gamePath(gameCode));
    }

    if (status === 'abandoned') {
        return (
            <EmptyPage title={quiz.title} body="You started this quiz again, so this round is closed and has no result.">
                <Link href={`/quizzes/${quiz.id}`} className="btn">
                    Back to the quiz
                </Link>
            </EmptyPage>
        );
    }

    // An attempt does not say its quiz's tags. The quiz may be unpublished by now; then the cloth has no topic colour.
    const details = await djangoGet(`/quizzes/${quiz.id}/`, QuizSchema);
    const topic = quizTopic(details.ok ? details.data.tags : []);

    if (status !== 'completed') {
        return <QuizPlayer attemptId={attemptId} quizId={quiz.id} title={quiz.title} total={total} topic={topic} />;
    }

    // An unpublished quiz cannot be bookmarked.
    const bookmark = details.ok ? await djangoGet(`/quizzes/${quiz.id}/bookmark/`, BookmarkResultSchema) : null;

    return <QuizResult attempt={attempt.data} topic={topic} isBookmarked={bookmark?.ok ? bookmark.data.is_bookmarked : null} />;
}

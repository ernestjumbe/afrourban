import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import Link from 'next/link';
import { notFound } from 'next/navigation';

import { FormMessage } from '@/components/account/form-message';
import { ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { BookmarkResultSchema } from '@/lib/bookmarks';
import { displayFontClass } from '@/lib/display-font';
import { parseId } from '@/lib/parse-id';
import { itemMetadata, pageMetadata } from '@/lib/share/metadata';
import { quizPattern, quizTopic } from '@/lib/topics';

import { QuizBookmarkButton } from '../_components/QuizBookmarkButton';
import { QuizTagLinks } from '../_components/QuizTagLinks';
import { StartQuizForm } from '../_components/StartQuizForm';
import { GameForm } from '../games/_components/GameForm';
import { gamePath } from '../games/_lib/game-code';
import { createGameAction } from '../games/actions';
import { AttemptListSchema, quizFacts, QuizSchema, type Quiz } from '../_lib/schemas';
import { getPublicQuiz, quizShare } from '../_lib/share';

/** The tags name the quiz, from what anyone may see of it. */
export async function generateMetadata({ params }: { params: Promise<{ quizId: string }> }): Promise<Metadata> {
    const quizId = parseId((await params).quizId);
    const quiz = quizId ? await getPublicQuiz(quizId) : null;
    const extra = { robots: { index: false } };

    return quiz?.ok ? itemMetadata(quizShare(quiz.data), `/quizzes/${quizId}`, extra) : pageMetadata('quiz', extra);
}

const RESULTS_SHOWN = 5;
const DAY = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

const HOW_IT_WORKS =
    'You get one question at a time, and each one has a time limit. Every right answer weaves a patterned strip into your cloth. You see the right answers at the end.';

/** The quiz's name and facts on its topic colour, with the main button. */
function QuizHero({ quiz, children }: { quiz: Quiz; children: ReactNode }) {
    const topic = quizTopic(quiz.tags);

    return (
        <section className={`detail-hero bleed ${topic}`}>
            <div aria-hidden="true" className={`detail-hero__edge ${quizPattern(topic)}`} />
            <div className="detail-hero__body">
                <h1 className={`title ${displayFontClass(quiz.title)}`}>{quiz.title}</h1>
                <div>
                    <p className="detail-hero__facts">{quizFacts(quiz)}</p>
                    {children}
                </div>
            </div>
        </section>
    );
}

/** For visitors who are not signed in: which quiz this is, and how to play it. */
async function SignedOutQuiz({ quizId }: { quizId: number }) {
    const path = `/quizzes/${quizId}`;
    const quiz = await getPublicQuiz(quizId);

    if (!quiz.ok) {
        if (quiz.status === 404) {
            notFound();
        }

        return <ListSignIn title="Quiz" body="Log in to play this quiz." path={path} />;
    }

    return (
        <div className="detail">
            <Link href="/quizzes" className="text-link detail__back">
                All quizzes
            </Link>
            <QuizHero quiz={quiz.data}>
                <Link href={`/login?callbackUrl=${encodeURIComponent(path)}`} className="btn btn-on-topic">
                    Log in to play
                </Link>
            </QuizHero>
            <section className="detail__section">
                <h2 className="heading">How it works</h2>
                <p className="reading">{HOW_IT_WORKS} You need an account to play.</p>
                <Link href="/registration" className="btn btn-line">
                    Create an account
                </Link>
            </section>
            <QuizTagLinks quiz={quiz.data} />
        </div>
    );
}

/** `/quizzes/[quizId]`: what the quiz is, a way to start or carry on, and the player's own results. */
export default async function QuizPage({ params }: { params: Promise<{ quizId: string }> }) {
    const quizId = parseId((await params).quizId);

    if (!quizId) {
        notFound();
    }

    if (!(await readAccessToken())) {
        return SignedOutQuiz({ quizId });
    }

    const [quiz, started, completed, bookmark] = await Promise.all([
        djangoGet(`/quizzes/${quizId}/`, QuizSchema),
        djangoGet(`/quizzes/attempts/?quiz_id=${quizId}&status=in_progress&page_size=1`, AttemptListSchema),
        djangoGet(`/quizzes/attempts/?quiz_id=${quizId}&status=completed&page_size=${RESULTS_SHOWN}`, AttemptListSchema),
        // Not a part of the quiz, because Django shows that to everyone.
        djangoGet(`/quizzes/${quizId}/bookmark/`, BookmarkResultSchema),
    ]);

    if (!quiz.ok) {
        if (quiz.status === 404) {
            notFound();
        }

        return <FormMessage status="error" message={quiz.message} />;
    }

    const topic = quizTopic(quiz.data.tags);
    const current = started.ok ? started.data.results[0] : undefined;
    const results = completed.ok ? completed.data.results : [];

    return (
        <div className="detail">
            <Link href="/quizzes" className="text-link detail__back">
                All quizzes
            </Link>
            <QuizHero quiz={quiz.data}>
                <div className="quiz-ways">
                    {current ? (
                        <Link href={`/quizzes/attempts/${current.id}`} className="btn btn-on-topic">
                            Carry on
                        </Link>
                    ) : (
                        <StartQuizForm quizId={quizId} label={results.length > 0 ? 'Play again' : 'Start the quiz'} className="btn btn-on-topic" />
                    )}
                    <GameForm
                        action={createGameAction}
                        label="Play with others"
                        pendingLabel="Opening the game…"
                        name="quiz_id"
                        value={quizId}
                        className="btn btn-on-topic-line"
                    />
                    {/* Left out when it is not known: it must never guess. */}
                    {bookmark.ok ? (
                        <QuizBookmarkButton
                            quiz={{ id: quizId, title: quiz.data.title, isBookmarked: bookmark.data.is_bookmarked }}
                            refreshes
                            className="btn btn-on-topic-line"
                        />
                    ) : null}
                </div>
            </QuizHero>
            {current ? (
                <section className="detail__section">
                    <h2 className="heading">You have already started</h2>
                    <p className="reading">
                        You have done {current.resolved_count} of {current.total_questions} questions. The clock on a question you have seen
                        keeps running while you are away.
                    </p>
                    <details className="start-again">
                        <summary className="btn btn-line">Start again</summary>
                        <p className="reading">This ends the quiz you have started. You cannot go back to it, and it does not get a score.</p>
                        <StartQuizForm quizId={quizId} label="Yes, start again" className="btn btn-danger" />
                    </details>
                </section>
            ) : (
                <section className="detail__section">
                    <h2 className="heading">How it works</h2>
                    <p className="reading">{HOW_IT_WORKS}</p>
                    <p className="reading">
                        To play with others, invite up to five people with a link. Everyone gets the same questions at the same time.
                    </p>
                </section>
            )}
            {results.length > 0 ? (
                <section className="detail__section">
                    <h2 className="heading">Your results</h2>
                    <ul className="rows">
                        {results.map((attempt) => (
                            <li key={attempt.id} className={`row ${topic}`}>
                                <span aria-hidden="true" className="row__mark" />
                                <Link
                                    href={attempt.game_code ? gamePath(attempt.game_code) : `/quizzes/attempts/${attempt.id}`}
                                    className="row__title block-link"
                                >
                                    {attempt.correct_count ?? 0} of {attempt.total_questions} right
                                </Link>
                                <span className="row__note">
                                    {attempt.game_code ? 'Played with others, ' : ''}
                                    {DAY.format(new Date(attempt.started_at))}
                                </span>
                            </li>
                        ))}
                    </ul>
                </section>
            ) : null}
            <QuizTagLinks quiz={quiz.data} />
        </div>
    );
}

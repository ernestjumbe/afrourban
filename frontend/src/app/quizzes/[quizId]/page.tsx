import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';

import { FormMessage } from '@/components/account/form-message';
import { ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { displayFontClass } from '@/lib/display-font';
import { parseId } from '@/lib/parse-id';
import { quizPattern, quizTopic } from '@/lib/topics';

import { StartQuizForm } from '../_components/StartQuizForm';
import { AttemptListSchema, quizFacts, QuizSchema } from '../_lib/schemas';

export const metadata: Metadata = {
    title: 'Quiz',
    robots: { index: false },
};

const RESULTS_SHOWN = 5;
const DAY = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

/** `/quizzes/[quizId]`: what the quiz is, a way to start or carry on, and the player's own results. */
export default async function QuizPage({ params }: { params: Promise<{ quizId: string }> }) {
    const quizId = parseId((await params).quizId);

    if (!quizId) {
        notFound();
    }

    if (!(await readAccessToken())) {
        return <ListSignIn title="Quiz" body="Log in to play this quiz." path={`/quizzes/${quizId}`} />;
    }

    const [quiz, started, completed] = await Promise.all([
        djangoGet(`/quizzes/${quizId}/`, QuizSchema),
        djangoGet(`/quizzes/attempts/?quiz_id=${quizId}&status=in_progress&page_size=1`, AttemptListSchema),
        djangoGet(`/quizzes/attempts/?quiz_id=${quizId}&status=completed&page_size=${RESULTS_SHOWN}`, AttemptListSchema),
    ]);

    if (!quiz.ok) {
        if (quiz.status === 404) {
            notFound();
        }

        return <FormMessage status="error" message={quiz.message} />;
    }

    const topic = quizTopic(quiz.data.tags.map((tag) => tag.name));
    const current = started.ok ? started.data.results[0] : undefined;
    const results = completed.ok ? completed.data.results : [];

    return (
        <div className="detail">
            <Link href="/quizzes" className="text-link detail__back">
                All quizzes
            </Link>
            <section className={`detail-hero bleed ${topic}`}>
                <div aria-hidden="true" className={`detail-hero__edge ${quizPattern(topic)}`} />
                <div className="detail-hero__body">
                    <div>
                        <h1 className={`title ${displayFontClass(quiz.data.title)}`}>{quiz.data.title}</h1>
                        <p className="detail-hero__facts">{quizFacts(quiz.data)}</p>
                    </div>
                </div>
            </section>
            <section className="detail__section">
                <h2 className="heading">{current ? 'You have already started' : 'How it works'}</h2>
                <p className="reading">
                    {current
                        ? `You have done ${current.resolved_count} of ${current.total_questions} questions. The clock on a question you have seen keeps running while you are away.`
                        : 'You get one question at a time, and each one has a time limit. Every right answer weaves a patterned strip into your cloth. You see the right answers at the end.'}
                </p>
                <div className="empty-page__actions">
                    {current ? (
                        <Link href={`/quizzes/attempts/${current.id}`} className="btn">
                            Carry on
                        </Link>
                    ) : null}
                    <StartQuizForm
                        quizId={quizId}
                        label={current ? 'Start again' : results.length > 0 ? 'Play again' : 'Start the quiz'}
                        className={current ? 'btn btn-line' : 'btn'}
                    />
                </div>
            </section>
            {results.length > 0 ? (
                <section className="detail__section">
                    <h2 className="heading">Your results</h2>
                    <ul className="rows">
                        {results.map((attempt) => (
                            <li key={attempt.id} className={`row ${topic}`}>
                                <span aria-hidden="true" className="row__mark" />
                                <Link href={`/quizzes/attempts/${attempt.id}`} className="row__title block-link">
                                    {attempt.correct_count ?? 0} of {attempt.total_questions} right
                                </Link>
                                <span className="row__note">{DAY.format(new Date(attempt.started_at))}</span>
                            </li>
                        ))}
                    </ul>
                </section>
            ) : null}
        </div>
    );
}

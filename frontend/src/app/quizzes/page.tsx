import Link from 'next/link';

import { EmptyPage } from '@/components/empty-page';
import { ListPage, ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { parsePage } from '@/lib/pagination';
import { pageMetadata } from '@/lib/share/metadata';

import { DailyQuestion } from './_components/DailyQuestion';
import { QuizBlocks } from './_components/QuizBlocks';
import { getDailyQuestion } from './_lib/daily-question';
import { QuizListSchema } from './_lib/schemas';

export const metadata = pageMetadata('quizzes', {
    // The list needs an account, so there is nothing here for a search engine.
    robots: { index: false },
});

type QuizzesPageProps = {
    searchParams: Promise<{ page?: string | string[] }>;
};

/** `/quizzes`: published quizzes for signed-in users, and one question for everyone else. */
export default async function QuizzesPage({ searchParams }: QuizzesPageProps) {
    if (!(await readAccessToken())) {
        const daily = await getDailyQuestion();

        return (
            <ListSignIn
                title="Quizzes"
                body={daily ? 'Anyone can answer the question of the day. Log in for all the quizzes.' : 'Log in to see the quizzes.'}
                path="/quizzes"
            >
                {daily ? <DailyQuestion data={daily} /> : null}
            </ListSignIn>
        );
    }

    const page = parsePage((await searchParams).page);
    const result = await djangoGet(`/quizzes/?page=${page}`, QuizListSchema);

    if (result.ok && result.data.count === 0) {
        return (
            <EmptyPage title="Quizzes" body="No quizzes are published yet.">
                <Link href="/" className="btn btn-line">
                    Back to the homepage
                </Link>
            </EmptyPage>
        );
    }

    return (
        <ListPage
            title="Quizzes"
            body="Short quizzes about Africa and African lives around the world. The bigger the block, the more questions it has."
            path="/quizzes"
            page={page}
            result={result}
            aside={
                <Link href="/quizzes/join" className="btn btn-line">
                    Join with a code
                </Link>
            }
            renderItems={(quizzes) => <QuizBlocks quizzes={quizzes} />}
        />
    );
}

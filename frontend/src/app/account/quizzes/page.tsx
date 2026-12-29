import Link from 'next/link';

import { QuizBookmarkButton } from '@/app/quizzes/_components/QuizBookmarkButton';
import { SavedQuizRows } from '@/app/quizzes/_components/SavedQuizRows';
import { QuizListSchema } from '@/app/quizzes/_lib/schemas';
import { FormMessage } from '@/components/account/form-message';
import { PageLinks } from '@/components/list-page';
import { djangoGet } from '@/lib/api/django-client';
import { parsePage } from '@/lib/pagination';
import { pageMetadata } from '@/lib/share/metadata';

export const metadata = pageMetadata('account-quizzes');

const PATH = '/account/quizzes';

type AccountQuizzesPageProps = { searchParams: Promise<{ page?: string | string[] }> };

/** `/account/quizzes`: every quiz the signed-in user bookmarked. Staff have no profile page, so this is their only list. */
export default async function AccountQuizzesPage({ searchParams }: AccountQuizzesPageProps) {
    const page = parsePage((await searchParams).page);
    const result = await djangoGet(`/quizzes/bookmarks/?page=${page}`, QuizListSchema);

    if (!result.ok) {
        return <FormMessage status="error" message={result.message} />;
    }

    const { count, results: quizzes } = result.data;

    if (count === 0) {
        return (
            <p className="reading">
                You have no saved quizzes yet.{' '}
                <Link href="/quizzes" className="text-link">
                    Find a quiz
                </Link>
            </p>
        );
    }

    return (
        <div className="flex flex-col gap-8">
            <p className="reading">
                Quizzes you have bookmarked. Only you see them.{' '}
                <Link href="/quizzes" className="text-link">
                    Find more quizzes
                </Link>
            </p>
            <section aria-labelledby="saved-quizzes-heading" className="panel people-section">
                <h2 id="saved-quizzes-heading" className="heading-sm">
                    Saved quizzes
                </h2>
                {quizzes.length > 0 ? (
                    <SavedQuizRows
                        quizzes={quizzes}
                        // Without `refreshes`: a removed row stays, so that a wrong press can be undone.
                        renderAction={({ id, title }) => <QuizBookmarkButton quiz={{ id, title, isBookmarked: true }} inList />}
                    />
                ) : (
                    <p className="reading">
                        There are no quizzes on this page of the list.{' '}
                        <Link href={PATH} className="text-link">
                            Back to the first page
                        </Link>
                    </p>
                )}
                {quizzes.length > 0 ? <PageLinks path={PATH} page={page} label="Saved quizzes" result={result.data} /> : null}
            </section>
        </div>
    );
}

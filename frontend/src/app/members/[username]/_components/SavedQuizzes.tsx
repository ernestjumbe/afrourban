import Link from 'next/link';

import { SavedQuizRows } from '@/app/quizzes/_components/SavedQuizRows';
import { QuizListSchema } from '@/app/quizzes/_lib/schemas';
import { FormMessage } from '@/components/account/form-message';
import { djangoGet } from '@/lib/api/django-client';

const SHOWN = 5;

/**
 * The viewer's own saved quizzes, for their own profile page only. Django answers
 * with the bookmarks of whoever asks, so this can never show someone else's.
 */
export async function SavedQuizzes() {
    const result = await djangoGet(`/quizzes/bookmarks/?page_size=${SHOWN}`, QuizListSchema);

    return (
        <section aria-label="Saved quizzes" className="profile-part">
            <div>
                <h2 className="heading">Saved quizzes</h2>
                <p className="reading">Only you see this.</p>
            </div>
            {!result.ok ? (
                <FormMessage status="error" message={result.message} />
            ) : result.data.count === 0 ? (
                <p className="reading">
                    You have no saved quizzes yet.{' '}
                    <Link href="/quizzes" className="text-link">
                        Find a quiz
                    </Link>
                </p>
            ) : (
                <SavedQuizRows quizzes={result.data.results} />
            )}
            {result.ok && result.data.count > result.data.results.length ? (
                <Link href="/account/quizzes" className="text-link text-link--tall justify-self-start">
                    See all {result.data.count}
                    <span className="sr-only"> in Saved quizzes</span>
                </Link>
            ) : null}
        </section>
    );
}

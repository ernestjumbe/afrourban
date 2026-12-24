import type { Metadata } from 'next';
import Link from 'next/link';

import { EmptyPage } from '@/components/empty-page';

export const metadata: Metadata = {
    title: 'Quizzes',
    description: 'Short quizzes about Africa and African lives around the world.',
    // Nothing to find here yet; remove when the first items are published.
    robots: { index: false },
};

/** `/quizzes`: placeholder until this section has content. */
export default function QuizzesPage() {
    return (
        <EmptyPage title="Quizzes" body="The quizzes are not open yet. They will be short, and cover the same topics as the stories.">
            <Link href="/registration" className="btn">
                Create an account
            </Link>
        </EmptyPage>
    );
}

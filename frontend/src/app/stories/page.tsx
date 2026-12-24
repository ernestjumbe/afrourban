import type { Metadata } from 'next';
import Link from 'next/link';

import { EmptyPage } from '@/components/empty-page';

export const metadata: Metadata = {
    title: 'Stories',
    description: 'Stories about African lives in music, food, art and style, and history.',
    // Nothing to find here yet; remove when the first items are published.
    robots: { index: false },
};

/** `/stories`: placeholder until this section has content. */
export default function StoriesPage() {
    return (
        <EmptyPage title="Stories" body="No stories are published yet. They will cover music, food, art and style, and history and community.">
            <Link href="/registration" className="btn">
                Create an account
            </Link>
        </EmptyPage>
    );
}

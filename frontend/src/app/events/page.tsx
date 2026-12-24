import type { Metadata } from 'next';
import Link from 'next/link';

import { EmptyPage } from '@/components/empty-page';

export const metadata: Metadata = {
    title: 'Events',
    description: 'African events, starting in Scandinavia.',
    // Nothing to find here yet; remove when the first items are published.
    robots: { index: false },
};

/** `/events`: placeholder until this section has content. */
export default function EventsPage() {
    return (
        <EmptyPage title="Events" body="No events are listed yet. We are starting in Scandinavia, and anyone will be able to add an event.">
            <Link href="/registration" className="btn">
                Create an account
            </Link>
        </EmptyPage>
    );
}

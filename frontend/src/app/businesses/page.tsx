import type { Metadata } from 'next';
import Link from 'next/link';

import { EmptyPage } from '@/components/empty-page';

export const metadata: Metadata = {
    title: 'Businesses',
    description: 'African-owned and African-inspired businesses, starting in Scandinavia.',
    // Nothing to find here yet; remove when the first items are published.
    robots: { index: false },
};

/** `/businesses`: placeholder until this section has content. */
export default function BusinessesPage() {
    return (
        <EmptyPage title="Businesses" body="The directory is not open yet. If you run a business, you can add it to your account now.">
            <Link href="/account/organizations/new" className="btn">
                Add your business
            </Link>
        </EmptyPage>
    );
}

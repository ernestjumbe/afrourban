import type { Metadata } from 'next';
import Link from 'next/link';

import { EmptyPage } from '@/components/empty-page';

export const metadata: Metadata = {
    title: 'Page not found',
};

/** Unknown address, or something this visitor may not see. */
export default function NotFound() {
    return (
        <EmptyPage title="Page not found" body="The address may be wrong, or the page has been moved or removed.">
            <Link href="/" className="btn">
                Go to the homepage
            </Link>
        </EmptyPage>
    );
}

import type { Metadata } from 'next';
import Link from 'next/link';

import { EmptyPage } from '@/components/empty-page';
import { ListPage, ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { parsePage } from '@/lib/pagination';

import { WeekLoom } from './_components/WeekLoom';
import { EventListSchema } from './_lib/schemas';
import { weaveWeeks } from './_lib/weeks';

export const metadata: Metadata = {
    title: 'Events',
    description: 'African events, starting in Scandinavia.',
    // The list needs an account, so there is nothing here for a search engine.
    robots: { index: false },
};

type EventsPageProps = {
    searchParams: Promise<{ page?: string | string[] }>;
};

/** `/events`: events that have not ended, soonest first, for signed-in users. */
export default async function EventsPage({ searchParams }: EventsPageProps) {
    if (!(await readAccessToken())) {
        return <ListSignIn title="Events" body="Log in to see what is coming up." path="/events" />;
    }

    const page = parsePage((await searchParams).page);
    const result = await djangoGet(`/events/?page=${page}`, EventListSchema);

    if (result.ok && result.data.count === 0) {
        return (
            <EmptyPage title="Events" body="No events are coming up.">
                <Link href="/" className="btn btn-line">
                    Back to the homepage
                </Link>
            </EmptyPage>
        );
    }

    return (
        <ListPage
            title={result.ok ? `${result.data.count} ${result.data.count === 1 ? 'thing' : 'things'} coming up` : 'Events'}
            body="Events week by week, soonest first. Press one to see more about it."
            path="/events"
            page={page}
            result={result}
            renderItems={(events) => weaveWeeks(events).map((week) => <WeekLoom key={week.id} week={week} />)}
        />
    );
}

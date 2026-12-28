import Link from 'next/link';

import { EmptyPage } from '@/components/empty-page';
import { ListPage, ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { parsePage } from '@/lib/pagination';
import { pageMetadata } from '@/lib/share/metadata';

import { EventFilterForm } from './_components/EventFilterForm';
import { WeekLoom } from './_components/WeekLoom';
import { filterLabel, filterQuery, parseEventFilters } from './_lib/filters';
import { EventListSchema, EventPlaceListSchema } from './_lib/schemas';
import { weaveWeeks } from './_lib/weeks';

export const metadata = pageMetadata('events', {
    // The list needs an account, so there is nothing here for a search engine.
    robots: { index: false },
});

type EventsPageProps = {
    searchParams: Promise<{ page?: string | string[]; topic?: string | string[]; place?: string | string[] }>;
};

/** `/events`: events that have not ended, soonest first, for signed-in users. `?topic=` and `?place=` narrow them. */
export default async function EventsPage({ searchParams }: EventsPageProps) {
    if (!(await readAccessToken())) {
        return <ListSignIn title="Events" body="Log in to see what is coming up." path="/events" />;
    }

    const params = await searchParams;
    const page = parsePage(params.page);
    const filters = parseEventFilters(params);
    const query = new URLSearchParams({ page: String(page), ...filterQuery(filters) });
    const [result, places] = await Promise.all([
        djangoGet(`/events/?${query}`, EventListSchema),
        djangoGet('/events/places/', EventPlaceListSchema),
    ]);
    // Without the places the list still works; only "Online" is offered then.
    const filterForm = <EventFilterForm filters={filters} places={places.ok ? places.data.results : []} />;
    const chosen = filterLabel(filters);
    const create = (
        <Link href="/account/hosting/new" className="btn btn-line">
            Create event
        </Link>
    );

    if (result.ok && result.data.count === 0 && chosen) {
        return (
            <EmptyPage title="Events" body={`Nothing is coming up for “${chosen}”. Try another topic or place.`}>
                {filterForm}
                {create}
            </EmptyPage>
        );
    }

    if (result.ok && result.data.count === 0) {
        return (
            <EmptyPage title="Events" body="No events are coming up.">
                {create}
                <Link href="/" className="btn btn-line">
                    Back to the homepage
                </Link>
            </EmptyPage>
        );
    }

    return (
        <ListPage
            title={result.ok ? `${result.data.count} ${result.data.count === 1 ? 'thing' : 'things'} coming up` : 'Events'}
            body="Events week by week, soonest first. Press one to see more about it. Times are local to each event, and online events name their time zone."
            path="/events"
            page={page}
            filters={filters}
            result={result}
            aside={filterForm}
            action={create}
            renderItems={(events) => weaveWeeks(events).map((week) => <WeekLoom key={week.id} week={week} />)}
        />
    );
}

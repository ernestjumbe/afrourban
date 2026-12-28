import Link from 'next/link';

import { BookmarkButton } from '@/app/events/_components/BookmarkButton';
import { EventRows } from '@/app/events/_components/EventRows';
import { EventListSchema } from '@/app/events/_lib/schemas';
import { FormMessage } from '@/components/account/form-message';
import { PageLinks } from '@/components/list-page';
import { djangoGet } from '@/lib/api/django-client';
import { parsePage } from '@/lib/pagination';
import { pageMetadata } from '@/lib/share/metadata';

export const metadata = pageMetadata('account-events');

const PATH = '/account/events';

const LISTS = [
    { when: 'upcoming', title: 'Coming up', empty: 'No saved events are coming up.' },
    { when: 'past', title: 'Past', empty: 'No past events here yet.' },
] as const;

/** Where a member hears about changes. */
const News = () => (
    <p className="reading">
        We tell you in your{' '}
        <Link href="/notifications" className="text-link">
            notifications
        </Link>{' '}
        when the time, place or title changes, or when an upcoming event is removed.
    </p>
);

type AccountEventsPageProps = {
    /** Each list has its own page number. */
    searchParams: Promise<Partial<Record<(typeof LISTS)[number]['when'], string | string[]>>>;
};

/** `/account/events`: every event the signed-in user bookmarked. Staff have no profile page, so this is their only list. */
export default async function AccountEventsPage({ searchParams }: AccountEventsPageProps) {
    const query = await searchParams;
    const lists = await Promise.all(
        LISTS.map(async (list) => {
            const page = parsePage(query[list.when]);

            return { ...list, page, result: await djangoGet(`/events/bookmarks/?when=${list.when}&page=${page}`, EventListSchema) };
        }),
    );

    // Said once, instead of two empty lists.
    if (lists.every(({ result }) => result.ok && result.data.count === 0)) {
        return (
            <div className="flex flex-col gap-4">
                <p className="reading">
                    You have not bookmarked any events yet.{' '}
                    <Link href="/events" className="text-link">
                        Find an event
                    </Link>
                </p>
                <News />
            </div>
        );
    }

    // Going to another page of one list keeps the page of the other.
    const pages = Object.fromEntries(lists.filter(({ page }) => page > 1).map(({ when, page }) => [when, String(page)]));

    return (
        <div className="flex flex-col gap-8">
            <div className="flex flex-col gap-4">
                <p className="reading">
                    Events you have bookmarked. Only you see them.{' '}
                    <Link href="/events" className="text-link">
                        Find more events
                    </Link>
                </p>
                <News />
            </div>
            {lists.map(({ when, title, empty, page, result }) => (
                <section key={when} id={when} aria-labelledby={`${when}-heading`} className="panel people-section">
                    <h2 id={`${when}-heading`} className="heading-sm">
                        {title}
                    </h2>
                    {!result.ok ? (
                        <FormMessage status="error" message={result.message} />
                    ) : (
                        <>
                            {result.data.results.length > 0 ? (
                                // Without `refreshes`: a removed row stays, so that a wrong press can be undone.
                                <EventRows
                                    events={result.data.results}
                                    renderAction={({ id, title: name, is_bookmarked: isBookmarked }) => (
                                        <BookmarkButton event={{ id, title: name, isBookmarked }} inList />
                                    )}
                                />
                            ) : (
                                <p className="reading">{result.data.count > 0 ? 'There are no events on this page of the list.' : empty}</p>
                            )}
                            <PageLinks path={PATH} page={page} filters={pages} param={when} label={title} result={result.data} />
                        </>
                    )}
                </section>
            ))}
        </div>
    );
}

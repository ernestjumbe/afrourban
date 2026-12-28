import Link from 'next/link';

import { BookmarkButton } from '@/app/events/_components/BookmarkButton';
import { pageMetadata } from '@/lib/share/metadata';

import { EventLists, hasNoEvents, loadEventLists, type EventListsQuery } from '../_components/EventLists';

export const metadata = pageMetadata('account-events');

const EMPTY = { upcoming: 'No saved events are coming up.', past: 'No past events here yet.' };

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

/** `/account/events`: every event the signed-in user bookmarked. Staff have no profile page, so this is their only list. */
export default async function AccountEventsPage({ searchParams }: { searchParams: Promise<EventListsQuery> }) {
    const lists = await loadEventLists('/events/bookmarks/', await searchParams);

    // Said once, instead of two empty lists.
    if (hasNoEvents(lists)) {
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
            <EventLists
                path="/account/events"
                lists={lists}
                empty={EMPTY}
                // Without `refreshes`: a removed row stays, so that a wrong press can be undone.
                renderAction={({ id, title, is_bookmarked: isBookmarked }) => (
                    <BookmarkButton event={{ id, title, isBookmarked }} inList />
                )}
            />
        </div>
    );
}

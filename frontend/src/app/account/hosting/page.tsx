import Link from 'next/link';

import { formatEventDay, formatEventStart } from '@/app/events/_lib/format';
import { categoryLabel, eventPlace, eventTimes, type EventItem } from '@/app/events/_lib/schemas';
import { buttonClassName } from '@/components/account/styles';
import { pageMetadata } from '@/lib/share/metadata';

import { EventLists, hasNoEvents, loadEventLists, type EventListsQuery } from '../_components/EventLists';

export const metadata = pageMetadata('hosting');

const EMPTY = { upcoming: 'You have no events coming up.', past: 'No past events here yet.' };

/** When and where, and then what kind of event it is and for whom. */
function detailLines(event: EventItem): string[] {
    return [
        [formatEventDay(event), formatEventStart(eventTimes(event)), eventPlace(event)].filter(Boolean).join(', '),
        `${categoryLabel(event.category)}, hosted by ${event.organization_name ?? 'you'}`,
    ];
}

/** `/account/hosting`: the events of the signed-in user, and of the Brand Spaces they own. */
export default async function HostingPage({ searchParams }: { searchParams: Promise<EventListsQuery> }) {
    const lists = await loadEventLists('/events/mine/', await searchParams);
    const isEmpty = hasNoEvents(lists);

    return (
        <div className="flex flex-col gap-8">
            <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
                <p className="reading">
                    {isEmpty
                        ? 'You have not created an event yet. Yours can be at a place in any country, or online.'
                        : 'Events that you hold, for yourself or for your Brand Spaces.'}
                </p>
                <Link href="/account/hosting/new" className={`${buttonClassName('primary')} shrink-0 self-start`}>
                    Create event
                </Link>
            </div>
            {isEmpty ? (
                <div aria-hidden="true" className="threads h-24" />
            ) : (
                <EventLists
                    path="/account/hosting"
                    lists={lists}
                    empty={EMPTY}
                    detailLines={detailLines}
                    renderAction={({ id, title }) => (
                        <Link href={`/account/hosting/${id}/edit`} className={buttonClassName('secondary')}>
                            Edit
                            <span className="sr-only"> {title}</span>
                        </Link>
                    )}
                />
            )}
        </div>
    );
}

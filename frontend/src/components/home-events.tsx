import Link from 'next/link';

import { formatEventWeekday } from '@/app/events/_lib/format';
import { eventPlace, type EventItem } from '@/app/events/_lib/schemas';
import { displayFontClass } from '@/lib/display-font';
import { eventTopic } from '@/lib/topics';

/** The next few events: topic colour, day, title and place. */
export function HomeEvents({ events }: { events: EventItem[] }) {
    return (
        <section className="home-events" aria-labelledby="home-events-title">
            <div className="home-events__intro">
                <h2 className="heading" id="home-events-title">
                    Then go out and meet people
                </h2>
                <Link href="/events" className="text-link home-events__all">
                    See all events
                </Link>
            </div>
            <ul className="rows home-events__list">
                {events.map((event) => (
                    <li key={event.id} className={`row ${eventTopic(event.category)}`}>
                        <span aria-hidden="true" className="row__mark" />
                        <span className="home-events__day">{formatEventWeekday(event.start_at)}</span>
                        <Link href={`/events/${event.id}`} className={`row__title block-link ${displayFontClass(event.title)}`}>
                            {event.title}
                        </Link>
                        <span className="row__note">{eventPlace(event)}</span>
                    </li>
                ))}
            </ul>
        </section>
    );
}

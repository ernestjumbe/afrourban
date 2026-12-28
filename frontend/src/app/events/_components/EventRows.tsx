import type { ReactNode } from 'react';
import Link from 'next/link';

import { displayFontClass } from '@/lib/display-font';
import { eventTopic } from '@/lib/topics';

import { formatEventDay, formatEventTime } from '../_lib/format';
import { categoryLabel, eventPlace, eventTimes, type EventItem } from '../_lib/schemas';

/** Upcoming events of one host, each a full-width block in its topic colour. */
export function EventBlocks({ events }: { events: EventItem[] }) {
    return (
        <ul className="event-blocks bleed">
            {events.map((event) => (
                <li key={event.id} className={`event-block ${eventTopic(event.category)}`}>
                    <span aria-hidden="true" className="event-block__edge pattern-bars" />
                    <div className="event-block__body">
                        <h3 className={`heading ${displayFontClass(event.title)}`}>
                            <Link href={`/events/${event.id}`} className="block-link">
                                {event.title}
                            </Link>
                        </h3>
                        <p>{[categoryLabel(event.category), formatEventTime(eventTimes(event)), eventPlace(event)].filter(Boolean).join(', ')}</p>
                    </div>
                </li>
            ))}
        </ul>
    );
}

type EventRowsProps = {
    events: EventItem[];
    /** Draws a button in each row. The rest of the row still opens the event. */
    renderAction?: (event: EventItem) => ReactNode;
    /** What to say below the title, a line each, in place of the category and day beside it. */
    detailLines?: (event: EventItem) => string[];
};

/** Events in a list, one quiet row each. The mark at the start is the topic colour. */
export function EventRows({ events, renderAction, detailLines }: EventRowsProps) {
    return (
        <ul className={`rows${detailLines ? ' rows--detailed' : ''}`}>
            {events.map((event) => (
                <li key={event.id} className={`row ${eventTopic(event.category)}`}>
                    <span aria-hidden="true" className="row__mark" />
                    <Link href={`/events/${event.id}`} className={`row__title block-link ${displayFontClass(event.title)}`}>
                        {event.title}
                    </Link>
                    {(detailLines?.(event) ?? [[categoryLabel(event.category), formatEventDay(event)].join(', ')]).map((line) => (
                        <span key={line} className="row__note">
                            {line}
                        </span>
                    ))}
                    {renderAction ? <div className="row__action">{renderAction(event)}</div> : null}
                </li>
            ))}
        </ul>
    );
}

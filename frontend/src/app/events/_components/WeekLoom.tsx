'use client';

import { Fragment, useState, type CSSProperties } from 'react';
import Link from 'next/link';

import type { LoomEvent, LoomWeek } from '../_lib/weeks';
import { BookmarkButton } from './BookmarkButton';

function EventDetail({ id, event, row }: { id: string; event: LoomEvent; row: number }) {
    return (
        <div id={id} className="week__detail" style={{ '--row': row } as CSSProperties}>
            <div className="week__summary">
                <h3 className={`heading ${event.titleClass}`}>{event.title}</h3>
                <p className="reading">
                    {[event.when, event.place].filter(Boolean).join(', ')}. {event.description}
                </p>
                {event.host && event.hostId ? (
                    <p className="reading">
                        Hosted by{' '}
                        <Link href={`/brand-spaces/${event.hostId}`} className="text-link">
                            {event.host}
                        </Link>
                    </p>
                ) : null}
            </div>
            <div className="empty-page__actions">
                <Link href={`/events/${event.id}`} className="btn btn-line">
                    See full details<span className="sr-only"> of {event.title}</span>
                </Link>
                {event.ticketsUrl ? (
                    <a href={event.ticketsUrl} rel="noopener noreferrer nofollow" className="btn btn-line">
                        Get tickets<span className="sr-only"> for {event.title}</span>
                    </a>
                ) : null}
                {event.joinUrl ? (
                    <a href={event.joinUrl} rel="noopener noreferrer nofollow" className="btn btn-line">
                        Join online<span className="sr-only"> for {event.title}</span>
                    </a>
                ) : null}
                {/* Last, because its label changes width: nothing after it can move. */}
                <BookmarkButton event={event} refreshes />
            </div>
        </div>
    );
}

/**
 * One week of events, a column a day. Width is how many days an event runs and
 * bare threads are free days. Pressing an event opens its details, and pressing
 * it again closes them: below the week on wide screens, and right below the event
 * on narrow ones, where the blocks stack in date order and name their day.
 */
export function WeekLoom({ week }: { week: LoomWeek }) {
    const [selectedId, setSelectedId] = useState<number | null>(null);
    const headingId = `week-${week.id}`;

    return (
        <section aria-labelledby={headingId} className="week">
            <h2 id={headingId} className="heading-sm">
                {week.label}
            </h2>
            <div className="bleed">
                <div aria-hidden="true" className="week__days">
                    {week.days.map((day) => (
                        <span key={day}>{day}</span>
                    ))}
                </div>
                <div className="week__loom">
                    {Array.from({ length: week.rows }, (_, row) => (
                        <span key={row} aria-hidden="true" className="week__threads threads" style={{ '--row': row + 1 } as CSSProperties} />
                    ))}
                    {week.events.map((event) => {
                        const isOpen = event.id === selectedId;
                        const detailId = `event-${event.id}`;

                        return (
                            <Fragment key={event.id}>
                                <button
                                    type="button"
                                    aria-expanded={isOpen}
                                    aria-controls={isOpen ? detailId : undefined}
                                    onClick={() => setSelectedId(isOpen ? null : event.id)}
                                    className={`week-event ${event.topic}`}
                                    style={{ '--column': event.column, '--days': event.span, '--row': event.row } as CSSProperties}
                                >
                                    <span aria-hidden="true" className="week-event__edge pattern-bars" />
                                    <span className="week-event__body">
                                        <span className="week-event__when">
                                            <span className="week-event__day">{event.day}, </span>
                                            {event.time}
                                        </span>
                                        <span className={`week-event__title ${event.titleClass}`}>{event.title}</span>
                                        <span className="week-event__meta">
                                            {[event.category, event.place].filter(Boolean).join(', ')}
                                        </span>
                                    </span>
                                </button>
                                {isOpen ? <EventDetail id={detailId} event={event} row={week.rows + 1} /> : null}
                            </Fragment>
                        );
                    })}
                </div>
            </div>
        </section>
    );
}

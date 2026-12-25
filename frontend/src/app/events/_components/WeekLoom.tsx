'use client';

import { useState, type CSSProperties } from 'react';
import Link from 'next/link';

import type { LoomWeek } from '../_lib/weeks';

/**
 * One week of events, a column a day. Width is how many days an event runs and
 * bare threads are free days. Pressing an event shows its details below. On
 * narrow screens the blocks stack in date order and name their day.
 */
export function WeekLoom({ week }: { week: LoomWeek }) {
    const [selectedId, setSelectedId] = useState(week.events[0]?.id);
    const selected = week.events.find((event) => event.id === selectedId) ?? week.events[0];

    if (!selected) {
        return null;
    }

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
                    {week.events.map((event) => (
                        <button
                            key={event.id}
                            type="button"
                            aria-pressed={event.id === selected.id}
                            onClick={() => setSelectedId(event.id)}
                            className={`week-event ${event.topic}`}
                            style={{ '--column': event.column, '--days': event.span, '--row': event.row } as CSSProperties}
                        >
                            <span aria-hidden="true" className="week-event__edge pattern-bars" />
                            <span className="week-event__body">
                                <span className="week-event__day">{event.day}</span>
                                <span className={`week-event__title ${event.titleClass}`}>{event.title}</span>
                                <span className="week-event__meta">
                                    {[event.category, event.place].filter(Boolean).join(', ')}
                                </span>
                            </span>
                        </button>
                    ))}
                </div>
            </div>
            <div aria-live="polite" className="week__detail">
                <div className="week__summary">
                    <h3 className={`heading ${selected.titleClass}`}>{selected.title}</h3>
                    <p className="reading">
                        {[selected.when, selected.place].filter(Boolean).join(', ')}. {selected.description}
                    </p>
                    {selected.host && selected.hostId ? (
                        <p className="reading">
                            Hosted by{' '}
                            <Link href={`/businesses/${selected.hostId}`} className="text-link">
                                {selected.host}
                            </Link>
                        </p>
                    ) : null}
                </div>
                <div className="empty-page__actions">
                    <Link href={`/events/${selected.id}`} className="btn btn-line">
                        See full details<span className="sr-only"> of {selected.title}</span>
                    </Link>
                    {selected.ticketsUrl ? (
                        <a href={selected.ticketsUrl} rel="noopener noreferrer nofollow" className="btn btn-line">
                            Get tickets<span className="sr-only"> for {selected.title}</span>
                        </a>
                    ) : null}
                    {selected.joinUrl ? (
                        <a href={selected.joinUrl} rel="noopener noreferrer nofollow" className="btn btn-line">
                            Join online<span className="sr-only"> for {selected.title}</span>
                        </a>
                    ) : null}
                </div>
            </div>
        </section>
    );
}

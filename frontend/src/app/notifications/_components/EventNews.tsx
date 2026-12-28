import Link from 'next/link';
import { CalendarDays, CalendarOff } from 'lucide-react';

import { formatEventDay, formatEventTime } from '@/app/events/_lib/format';
import { displayFontClass } from '@/lib/display-font';
import { eventTopic } from '@/lib/topics';

import type { EventChanged, EventNewsItem } from '../_lib/schemas';

type EventNewsProps = { item: EventNewsItem };
type Place = EventChanged['event']['new']['place'];

const eventPath = (id: number) => `/events/${id}`;

/** Venue, town and country, or "Online". */
function placeName({ type, venue, city, country }: Place): string {
    return type === 'web' ? 'Online' : [venue, city, country].filter(Boolean).join(', ');
}

const hasMoved = (before: Place, after: Place) => before.type !== after.type || placeName(before) !== placeName(after);

type Line = { text: string; isOld?: boolean };

/** The API says that the place changed, but not a new street or web address. Those are on the event's page. */
function placeLines(before: Place, after: Place): Line[] {
    if (hasMoved(before, after)) {
        return [{ text: `New place: ${placeName(after)}` }, { text: `Before: ${placeName(before)}`, isOld: true }];
    }

    return [{ text: after.type === 'web' ? 'The link to join has changed.' : 'The address has changed.' }];
}

/** What is new and what it was before, a line each. What decides whether somebody can come stands first. */
function changeLines({ changed, old, new: now }: EventChanged['event']): Line[] {
    return [
        ...(changed.includes('time')
            ? [
                  { text: `New time: ${formatEventTime(now.start_at, now.end_at)}` },
                  { text: `Before: ${formatEventTime(old.start_at, old.end_at)}`, isOld: true },
              ]
            : []),
        ...(changed.includes('place') ? placeLines(old.place, now.place) : []),
        ...(changed.includes('title') ? [{ text: `It was called ${old.title}.`, isOld: true }] : []),
    ];
}

/** The news itself when there is one thing to say. The lines below say the rest. */
function whatChanged({ changed, old, new: now }: EventChanged['event']): string {
    if (changed.length === 1) {
        switch (changed[0]) {
            case 'time':
                return 'has a new time';
            case 'title':
                return 'has a new name';
            case 'place':
                return hasMoved(old.place, now.place) ? 'has moved' : 'has changed';
        }
    }

    return 'has changed';
}

/**
 * Where news about people has a picture: a calendar on the event's topic. A removed event has no topic, and neither have some
 * changed ones, so its calendar is crossed out.
 */
export function EventPicture({ item }: EventNewsProps) {
    const topic = item.kind === 'event_changed' ? eventTopic(item.event.category) : 'topic-none';
    const Icon = item.kind === 'event_changed' ? CalendarDays : CalendarOff;

    return (
        <span aria-hidden="true" className={`${topic} notification__event`}>
            <Icon size={26} />
        </span>
    );
}

/** What happened to the event. It never says who did it, and never "cancelled": we do not know that. */
export function EventText({ item }: EventNewsProps) {
    const { title } = item.kind === 'event_changed' ? item.event.new : item.event.old;
    const lines: Line[] = item.kind === 'event_changed' ? changeLines(item.event) : [{ text: `It was planned for ${formatEventDay(item.event.old.start_at)}.` }];

    return (
        <>
            <p className="notification__text">
                {item.kind === 'event_changed' ? (
                    <>
                        <Link href={eventPath(item.event.id)} className={`notification__name ${displayFontClass(title)}`}>
                            {title}
                        </Link>{' '}
                        {whatChanged(item.event)}
                    </>
                ) : (
                    <>
                        <strong className={displayFontClass(title)}>{title}</strong> is not on AfroUrban any more
                    </>
                )}
            </p>
            {lines.map(({ text, isOld }) => (
                <p key={text} className={isOld ? 'notification__detail notification__detail--old' : 'notification__detail'}>
                    {text}
                </p>
            ))}
        </>
    );
}

/** Nothing can be done about a removed event. */
export function EventActions({ item }: EventNewsProps) {
    if (item.kind === 'event_removed') {
        return null;
    }

    return (
        <Link href={eventPath(item.event.id)} className="btn btn-line">
            See event<span className="sr-only"> {item.event.new.title}</span>
        </Link>
    );
}

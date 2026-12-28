import { displayFontClass } from '@/lib/display-font';
import { eventTopic, type TopicClass } from '@/lib/topics';

import { formatEventStart, formatEventTime, localDay } from './format';
import { categoryLabel, eventPlace, eventTimes, type EventItem } from './schemas';

const DAY_MS = 24 * 60 * 60 * 1000;

/** For days that `localDay` has made: midnights in UTC that stand for a date. */
const utc = (options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat('en-GB', { ...options, timeZone: 'UTC' });
const COLUMN_DAY = utc({ weekday: 'short', day: 'numeric' });
const EVENT_DAY = utc({ weekday: 'short', day: 'numeric', month: 'short' });
const DAY_ONLY = utc({ day: 'numeric' });
const DAY_MONTH = utc({ day: 'numeric', month: 'long' });
const DAY_MONTH_YEAR = utc({ day: 'numeric', month: 'long', year: 'numeric' });

/** One event, ready to draw. Text is made on the server, so the browser cannot format it differently. */
export type LoomEvent = {
    id: number;
    title: string;
    titleClass: string;
    topic: TopicClass;
    category: string;
    place: string;
    day: string;
    /** Start time where the event is, such as `19:00`, or `19:00 London time` online. */
    time: string;
    when: string;
    description: string;
    host: string | null;
    hostId: number | null;
    joinUrl: string | null;
    ticketsUrl: string | null;
    isBookmarked: boolean;
    /** Where the block sits: first day (1 is Monday), number of days, and row. */
    column: number;
    span: number;
    row: number;
};

export type LoomWeek = {
    /** The Monday, as `YYYY-MM-DD`. */
    id: string;
    label: string;
    days: string[];
    rows: number;
    events: LoomEvent[];
};

function weekLabel(monday: number): string {
    const start = new Date(monday);
    const end = new Date(monday + 6 * DAY_MS);
    const sameYear = start.getUTCFullYear() === end.getUTCFullYear();
    const sameMonth = sameYear && start.getUTCMonth() === end.getUTCMonth();
    const from = sameMonth ? DAY_ONLY : sameYear ? DAY_MONTH : DAY_MONTH_YEAR;

    return `${from.format(start)} to ${DAY_MONTH_YEAR.format(end)}`;
}

/**
 * Sort events into weeks, Monday to Sunday where each event is. A block covers every day the
 * event runs. An event that runs past Sunday stops at the edge of the week it
 * starts in; its full dates are in `when`. Events that share a day go on
 * separate rows.
 *
 * Events come in the order in which they start. Far apart, that is not always the
 * order of their days, so they are sorted by day first.
 */
export function weaveWeeks(events: EventItem[]): LoomWeek[] {
    const weeks = new Map<number, { week: LoomWeek; rowEnds: number[] }>();

    const byDay = events
        .map((event) => ({ event, firstDay: localDay(Date.parse(event.start_at), event.timezone) }))
        .sort((a, b) => a.firstDay - b.firstDay);

    for (const { event, firstDay } of byDay) {
        // An event that ends at midnight does not run on the next day.
        const lastDay = Math.max(firstDay, localDay(Date.parse(event.end_at) - 1, event.timezone));
        const column = ((new Date(firstDay).getUTCDay() + 6) % 7) + 1;
        const monday = firstDay - (column - 1) * DAY_MS;
        const span = Math.min((lastDay - firstDay) / DAY_MS + 1, 8 - column);

        const entry = weeks.get(monday) ?? {
            week: {
                id: new Date(monday).toISOString().slice(0, 10),
                label: weekLabel(monday),
                days: Array.from({ length: 7 }, (_, index) => COLUMN_DAY.format(monday + index * DAY_MS)),
                rows: 0,
                events: [],
            },
            rowEnds: [],
        };
        weeks.set(monday, entry);

        const free = entry.rowEnds.findIndex((end) => end < column);
        const row = free === -1 ? entry.rowEnds.length : free;
        entry.rowEnds[row] = column + span - 1;
        entry.week.rows = entry.rowEnds.length;

        const isOnline = event.location.type === 'web';

        entry.week.events.push({
            id: event.id,
            title: event.title,
            titleClass: displayFontClass(event.title),
            topic: eventTopic(event.category),
            category: categoryLabel(event.category),
            place: eventPlace(event),
            day: EVENT_DAY.format(firstDay),
            time: formatEventStart(eventTimes(event)),
            when: formatEventTime(eventTimes(event)),
            description: event.description,
            host: event.organization_name,
            hostId: event.organization_id,
            joinUrl: isOnline ? event.location.web_url : null,
            ticketsUrl: event.tickets_url,
            isBookmarked: event.is_bookmarked,
            column,
            span,
            row: row + 1,
        });
    }

    return [...weeks.values()].map(({ week }) => week);
}

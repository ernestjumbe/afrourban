const DAY = new Intl.DateTimeFormat('en-GB', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
});
const TIME = new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: 'UTC' });

/**
 * When an event takes place. Events have no time zone of their own and the
 * server does not know the reader's, so times are UTC and say so.
 */
export function formatEventTime(startAt: string, endAt: string): string {
    const start = new Date(startAt);
    const end = new Date(endAt);
    const startDay = DAY.format(start);
    const endDay = DAY.format(end);

    return `${startDay}, ${TIME.format(start)} to ${startDay === endDay ? '' : `${endDay}, `}${TIME.format(end)} UTC`;
}

/** The day an event starts, in UTC. */
export function formatEventDay(startAt: string): string {
    return DAY.format(new Date(startAt));
}

const SHORT_DAY = new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });

/** Like `formatEventDay` without the year, for short lists of what is next. */
export function formatEventWeekday(startAt: string): string {
    return SHORT_DAY.format(new Date(startAt));
}

const HEADLINE_DAY = new Intl.DateTimeFormat('en-GB', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' });
const DAY_MS = 24 * 60 * 60 * 1000;

/**
 * When an event takes place, short enough to read at a glance. The year is left
 * out when it is this year, and so is the end day of an event that runs into the
 * next morning.
 */
export function formatEventHeadline(startAt: string, endAt: string, now = new Date()): string {
    const start = new Date(startAt);
    const end = new Date(endAt);
    const day = (date: Date) =>
        `${HEADLINE_DAY.format(date)}${date.getUTCFullYear() === now.getUTCFullYear() ? '' : ` ${date.getUTCFullYear()}`}`;
    const endDay = end.getTime() - start.getTime() < DAY_MS ? '' : `${day(end)}, `;

    return `${day(start)}, ${TIME.format(start)} to ${endDay}${TIME.format(end)} UTC`;
}

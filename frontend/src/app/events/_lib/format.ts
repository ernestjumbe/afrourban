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

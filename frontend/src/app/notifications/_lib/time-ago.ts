const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

const AGO = new Intl.RelativeTimeFormat('en-GB', { numeric: 'always' });
/** No year: notifications are deleted after 90 days. */
const DATE = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', timeZone: 'UTC' });

/** `5 minutes ago` on the first day, because an invite does not stay open for long. Then the date. */
export function timeAgo(createdAt: string, now: number): string {
    const age = now - Date.parse(createdAt);

    if (age < MINUTE) {
        return 'Just now';
    }

    if (age < HOUR) {
        return AGO.format(-Math.floor(age / MINUTE), 'minute');
    }

    return age < DAY ? AGO.format(-Math.floor(age / HOUR), 'hour') : DATE.format(new Date(createdAt));
}

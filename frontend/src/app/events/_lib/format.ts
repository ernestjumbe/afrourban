/** What decides how the time of an event is written. */
export type EventTimes = {
    start_at: string;
    end_at: string;
    /** Such as `Africa/Lagos`. */
    timezone: string;
    isOnline: boolean;
};

/** The day of an event is the same at a place and online. */
type EventStart = Pick<EventTimes, 'start_at' | 'timezone'>;

const STYLES = {
    day: { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' },
    shortDay: { weekday: 'short', day: 'numeric', month: 'short' },
    headlineDay: { weekday: 'long', day: 'numeric', month: 'long' },
    time: { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' },
    date: { year: 'numeric', month: 'numeric', day: 'numeric' },
} satisfies Record<string, Intl.DateTimeFormatOptions>;

type Style = keyof typeof STYLES;
type Formatters = { zone: string } & Record<Style, Intl.DateTimeFormat>;

/** Making a formatter is slow, and a list has many events in few time zones. */
const formattersByZone = new Map<string, Formatters>();

function makeFormatters(zone: string): Formatters {
    const make = (style: Style) => new Intl.DateTimeFormat('en-GB', { ...STYLES[style], timeZone: zone });

    return { zone, day: make('day'), shortDay: make('shortDay'), headlineDay: make('headlineDay'), time: make('time'), date: make('date') };
}

function formattersFor(timezone: string): Formatters {
    let formatters = formattersByZone.get(timezone);

    if (!formatters) {
        try {
            formatters = makeFormatters(timezone);
        } catch {
            // Django can know a newer time zone than Node.js. One event must not break a whole list.
            formatters = makeFormatters('UTC');
        }

        formattersByZone.set(timezone, formatters);
    }

    return formatters;
}

/** Whose clock it is: "local time" at a place, "London time" online, or "UTC". */
export function clockName(zone: string, isOnline: boolean): string {
    const name = zone.slice(zone.lastIndexOf('/') + 1).replaceAll('_', ' ');

    if (name === 'UTC') {
        return 'UTC';
    }

    return isOnline ? `${name} time` : 'local time';
}

/** The day where the event is, as the UTC midnight of that date, so that days can be counted. */
export function localDay(instant: number, timezone: string): number {
    const parts = formattersFor(timezone).date.formatToParts(instant);
    const part = (type: 'year' | 'month' | 'day') => Number(parts.find((candidate) => candidate.type === type)?.value);

    return Date.UTC(part('year'), part('month') - 1, part('day'));
}

/** What a clock there shows at that moment, as a `datetime-local` field takes it: `2027-01-10T18:00`. */
export function localDateTime(instant: string, timezone: string): string {
    const moment = new Date(instant);
    const day = new Date(localDay(moment.getTime(), timezone)).toISOString().slice(0, 10);

    return `${day}T${formattersFor(timezone).time.format(moment)}`;
}

/** When an event takes place, by the clock there. */
export function formatEventTime({ start_at, end_at, timezone, isOnline }: EventTimes): string {
    const { zone, day, time } = formattersFor(timezone);
    const start = new Date(start_at);
    const end = new Date(end_at);
    const startDay = day.format(start);
    const endDay = day.format(end);

    return `${startDay}, ${time.format(start)} to ${startDay === endDay ? '' : `${endDay}, `}${time.format(end)} ${clockName(zone, isOnline)}`;
}

/** The time an event starts: `19:00` by the clock at a place, and `19:00 London time` when that is not clear. */
export function formatEventStart({ start_at, timezone, isOnline }: Omit<EventTimes, 'end_at'>): string {
    const { zone, time } = formattersFor(timezone);
    const start = time.format(new Date(start_at));
    const clock = clockName(zone, isOnline);

    return clock === 'local time' ? start : `${start} ${clock}`;
}

/** The day an event starts, where it is. */
export function formatEventDay({ start_at, timezone }: EventStart): string {
    return formattersFor(timezone).day.format(new Date(start_at));
}

/** Like `formatEventDay` without the year, for short lists of what is next. */
export function formatEventWeekday({ start_at, timezone }: EventStart): string {
    return formattersFor(timezone).shortDay.format(new Date(start_at));
}

const DAY_MS = 24 * 60 * 60 * 1000;

/**
 * When an event takes place, short enough to read at a glance. The year is left
 * out when it is this year, and so is the end day of an event that runs into the
 * next morning.
 */
export function formatEventHeadline({ start_at, end_at, timezone, isOnline }: EventTimes, now = new Date()): string {
    const { zone, headlineDay, time } = formattersFor(timezone);
    const start = new Date(start_at);
    const end = new Date(end_at);
    const year = (date: Date) => new Date(localDay(date.getTime(), timezone)).getUTCFullYear();
    const day = (date: Date) => `${headlineDay.format(date)}${year(date) === year(now) ? '' : ` ${year(date)}`}`;
    const endDay = end.getTime() - start.getTime() < DAY_MS ? '' : `${day(end)}, `;

    return `${day(start)}, ${time.format(start)} to ${endDay}${time.format(end)} ${clockName(zone, isOnline)}`;
}

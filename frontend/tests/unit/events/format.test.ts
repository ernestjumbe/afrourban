import { describe, expect, it } from 'vitest';

import { formatEventDay, formatEventHeadline, formatEventStart, formatEventTime, formatEventWeekday, localDay, type EventTimes } from '@/app/events/_lib/format';

const at = (timezone: string, start_at: string, end_at: string, isOnline = false): EventTimes => ({ start_at, end_at, timezone, isOnline });

describe('event times', () => {
    it.each<[string, EventTimes, string]>([
        ['Lagos', at('Africa/Lagos', '2027-01-10T17:00:00Z', '2027-01-10T20:00:00Z'), 'Sun, 10 Jan 2027, 18:00 to 21:00 local time'],
        ['London in winter', at('Europe/London', '2027-01-10T18:00:00Z', '2027-01-10T20:00:00Z'), 'Sun, 10 Jan 2027, 18:00 to 20:00 local time'],
        ['London in summer', at('Europe/London', '2027-07-10T17:00:00Z', '2027-07-10T19:00:00Z'), 'Sat, 10 Jul 2027, 18:00 to 20:00 local time'],
        [
            'Los Angeles, on the day before the one in UTC, and past midnight',
            at('America/Los_Angeles', '2027-01-11T04:00:00Z', '2027-01-11T10:00:00Z'),
            'Sun, 10 Jan 2027, 20:00 to Mon, 11 Jan 2027, 02:00 local time',
        ],
        ['online in London', at('Europe/London', '2027-07-10T17:00:00Z', '2027-07-10T19:00:00Z', true), 'Sat, 10 Jul 2027, 18:00 to 20:00 London time'],
        ['online in New York', at('America/New_York', '2027-01-10T17:00:00Z', '2027-01-10T18:00:00Z', true), 'Sun, 10 Jan 2027, 12:00 to 13:00 New York time'],
        ['online in UTC', at('UTC', '2027-01-10T17:00:00Z', '2027-01-10T18:00:00Z', true), 'Sun, 10 Jan 2027, 17:00 to 18:00 UTC'],
        ['UTC under its other name', at('Etc/UTC', '2027-01-10T17:00:00Z', '2027-01-10T18:00:00Z', true), 'Sun, 10 Jan 2027, 17:00 to 18:00 UTC'],
        ['a place that still has UTC', at('UTC', '2027-01-10T17:00:00Z', '2027-01-10T18:00:00Z'), 'Sun, 10 Jan 2027, 17:00 to 18:00 UTC'],
        ['a zone that Node.js does not know', at('Africa/Wakanda', '2027-01-10T17:00:00Z', '2027-01-10T18:00:00Z'), 'Sun, 10 Jan 2027, 17:00 to 18:00 UTC'],
    ])('are by the clock there: %s', (_name, times, expected) => {
        expect(formatEventTime(times)).toBe(expected);
    });

    it('have the day and the start there', () => {
        const event = at('America/Los_Angeles', '2027-01-11T04:00:00Z', '2027-01-11T06:00:00Z');

        expect(formatEventDay(event)).toBe('Sun, 10 Jan 2027');
        expect(formatEventWeekday(event)).toMatch(/^Sun,? 10 Jan$/);
        expect(formatEventStart(event)).toBe('20:00');
        expect(localDay(Date.parse(event.start_at), event.timezone)).toBe(Date.UTC(2027, 0, 10));
    });
});

describe('the headline', () => {
    const now = new Date('2026-12-25T12:00:00Z');

    it('gives the day in full once, unless an event runs for a day or more', () => {
        expect(formatEventHeadline(at('Africa/Lagos', '2026-12-26T21:00:00Z', '2026-12-27T03:00:00Z'), now)).toBe('Saturday 26 December, 22:00 to 04:00 local time');
        expect(formatEventHeadline(at('UTC', '2026-12-31T10:00:00Z', '2027-01-02T18:00:00Z', true), now)).toBe(
            'Thursday 31 December, 10:00 to Saturday 2 January 2027, 18:00 UTC',
        );
    });

    it('leaves out the year when it is this year there', () => {
        // Already 2027 in Lagos, and still 2026 in Los Angeles.
        expect(formatEventHeadline(at('Africa/Lagos', '2026-12-31T23:30:00Z', '2027-01-01T02:00:00Z'), now)).toBe('Friday 1 January 2027, 00:30 to 03:00 local time');
        expect(formatEventHeadline(at('America/Los_Angeles', '2027-01-01T04:00:00Z', '2027-01-01T06:00:00Z'), now)).toBe(
            'Thursday 31 December, 20:00 to 22:00 local time',
        );
    });
});

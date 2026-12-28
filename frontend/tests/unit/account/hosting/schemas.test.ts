// @vitest-environment node
import { describe, expect, it } from 'vitest';

import { eventFieldErrors, eventFormValues, parseEventForm, type EventFormValues } from '@/app/account/hosting/_lib/schemas';
import { groupTimeZones, timeZones } from '@/app/account/hosting/_lib/time-zones';

import { event, onlineEvent, values } from './fixtures';

const errorsOf = (changes: Partial<EventFormValues>) => {
    const parsed = parseEventForm(values(changes));

    return parsed.ok ? {} : parsed.fieldErrors;
};

describe('eventFormValues', () => {
    it('shows the clock in Lagos', () => {
        expect(eventFormValues(event)).toMatchObject({
            host: '',
            location_type: 'physical',
            place_id: '3',
            place_label: 'Lagos, Nigeria',
            latitude: '6.449',
            start_local: '2027-01-10T18:00',
            end_local: '2027-01-10T23:00',
        });
    });

    it('shows the clock in London in summer, also when it is another day there', () => {
        expect(eventFormValues(onlineEvent)).toMatchObject({ location_type: 'web', start_local: '2027-07-10T18:00', place_id: '' });
        expect(eventFormValues({ ...onlineEvent, end_at: '2027-07-10T23:30:00Z' }).end_local).toBe('2027-07-11T00:30');
    });

    it('starts a new event at a place, without a time zone', () => {
        expect(eventFormValues()).toMatchObject({ host: '', location_type: 'physical', timezone: '', start_local: '' });
    });
});

describe('parseEventForm', () => {
    it('turns a saved event into the same event', () => {
        expect(parseEventForm(values())).toEqual({
            ok: true,
            input: {
                title: 'Afrobeats Night',
                description: 'Come along.',
                category: 'music',
                start_local: '2027-01-10T18:00',
                end_local: '2027-01-10T23:00',
                tickets_url: null,
                location: {
                    type: 'physical',
                    place_id: 3,
                    venue: 'Freedom Park',
                    street: '1 Hospital Road',
                    postcode: null,
                    latitude: 6.449,
                    longitude: 3.396,
                },
            },
        });
    });

    it('sends only the link and the time zone of an online event', () => {
        const parsed = parseEventForm(values({ location_type: 'web', web_url: 'example.com/live', timezone: 'Europe/London' }));

        expect(parsed).toMatchObject({ ok: true, input: { timezone: 'Europe/London' } });
        expect(parsed.ok && parsed.input.location).toEqual({ type: 'web', web_url: 'https://example.com/live' });
    });

    it('takes an address with only a town', () => {
        const parsed = parseEventForm(values({ venue: ' ', address_street: '', latitude: '' }));

        expect(parsed.ok && parsed.input.location).toEqual({
            type: 'physical',
            place_id: 3,
            venue: null,
            street: null,
            postcode: null,
            latitude: null,
            longitude: null,
        });
    });

    it('says everything that is missing at once', () => {
        const empty = Object.fromEntries(Object.keys(values()).map((name) => [name, ''])) as EventFormValues;
        const names = (location_type: string) => {
            const parsed = parseEventForm({ ...empty, location_type });

            return parsed.ok ? [] : Object.keys(parsed.fieldErrors).sort();
        };

        expect(names('physical')).toEqual(['category', 'description', 'end_local', 'place_id', 'start_local', 'title']);
        expect(names('web')).toEqual(['category', 'description', 'end_local', 'start_local', 'timezone', 'title', 'web_url']);
    });

    it.each(['2027-01-10T18:00', '2027-01-10T17:59'])('refuses an end at %s, which is not after the start', (end_local) => {
        expect(errorsOf({ end_local })).toEqual({ end_local: ['The end must be after the start.'] });
    });

    it.each([
        ['title', 255],
        ['description', 1000],
        ['venue', 200],
        ['address_street', 200],
        ['address_postcode', 32],
    ])('takes %s up to %i characters', (name, max) => {
        expect(errorsOf({ [name]: 'x'.repeat(max) })).toEqual({});
        expect(errorsOf({ [name]: 'x'.repeat(max + 1) })).toEqual({ [name]: [`Use ${max} characters or fewer.`] });
    });

    it('counts a new line as one character, as the field does', () => {
        const parsed = parseEventForm(values({ description: `${'x'.repeat(499)}\r\n${'x'.repeat(500)}` }));

        expect(parsed.ok && parsed.input.description).toHaveLength(1000);
    });

    it.each([
        [{ category: 'rave' }, 'category'],
        [{ tickets_url: 'not a link' }, 'tickets_url'],
        [{ location_type: 'web', web_url: 'javascript:alert(1)' }, 'web_url'],
        [{ start_local: '12027-01-10T18:00' }, 'start_local'],
    ])('refuses %o', (changes, field) => {
        expect(Object.keys(errorsOf(changes))).toEqual([field]);
    });
});

it('puts the errors of the API under the fields of the form', () => {
    expect(
        eventFieldErrors({
            'location.street': ['Too long.'],
            location_street: ['Really.'],
            location_web_url: ['Bad link.'],
            location_city: ['Unknown town.'],
            place_id: ['Hidden town.'],
            end_at: ['Too early.'],
            start_local: ['This time does not exist on that day.'],
            organization_id: ['Unknown.'],
            timezone: ['Unknown zone.'],
        }),
    ).toEqual({
        address_street: ['Too long.', 'Really.'],
        web_url: ['Bad link.'],
        place_id: ['Unknown town.', 'Hidden town.'],
        end_local: ['Too early.'],
        start_local: ['This time does not exist on that day.'],
        host: ['Unknown.'],
        timezone: ['Unknown zone.'],
    });
});

describe('time zones', () => {
    it('lists every region, with UTC first and once', () => {
        const names = timeZones();

        expect(names[0]).toBe('UTC');
        expect(names.filter((name) => name === 'UTC')).toHaveLength(1);
        expect(names).toEqual(expect.arrayContaining(['Africa/Lagos', 'America/New_York', 'Europe/London']));
    });

    it('groups them by region, in words', () => {
        expect(groupTimeZones(['UTC', 'Africa/Lagos', 'America/New_York', 'America/Argentina/Salta'])).toEqual([
            { region: 'Africa', zones: [{ value: 'Africa/Lagos', label: 'Lagos' }] },
            {
                region: 'America',
                zones: [
                    { value: 'America/New_York', label: 'New York' },
                    { value: 'America/Argentina/Salta', label: 'Argentina, Salta' },
                ],
            },
        ]);
    });
});

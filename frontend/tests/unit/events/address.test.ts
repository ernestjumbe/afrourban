import { describe, expect, it } from 'vitest';

import { eventAddress, mapUrl, type EventItem } from '@/app/events/_lib/schemas';

const place = { type: 'physical', web_url: null, venue: 'Hall', street: '1 Main Street', city: 'Leeds', postcode: 'LS1', state: 'England', country: 'United Kingdom' };
const lines = (location: Partial<EventItem['location']>) => eventAddress({ location: { ...place, ...location } } as EventItem);
const query = (url: string) => new URL(url).searchParams.get('query');

describe('eventAddress', () => {
    it.each([
        [{}, 'Leeds LS1, England, United Kingdom'],
        [{ postcode: null }, 'Leeds, England, United Kingdom'],
        [{ postcode: '', state: '' }, 'Leeds, United Kingdom'],
        [{ city: 'Accra', state: 'Accra', postcode: null, country: 'Ghana' }, 'Accra, Ghana'],
        [{ city: 'Singapore', state: 'Singapore', postcode: '018956', country: 'Singapore' }, 'Singapore 018956'],
    ])('has no stray commas and names a town once: %o', (location, town) => {
        expect(lines(location)).toEqual(['Hall', '1 Main Street', town]);
    });
});

describe('mapUrl', () => {
    it('uses the exact point when both coordinates are known, also on the equator', () => {
        expect(query(mapUrl(['1 Main Street', 'Leeds'], { latitude: 0, longitude: -0.0573 }))).toBe('0,-0.0573');
    });

    it.each([undefined, {}, { latitude: null, longitude: null }, { latitude: 5, longitude: null }])('searches for the address otherwise: %o', (point) => {
        expect(query(mapUrl(['1 Main Street', 'Leeds'], point))).toBe('1 Main Street, Leeds');
    });
});

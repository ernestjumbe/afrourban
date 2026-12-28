import { eventFormValues, type EventFormValues } from '@/app/account/hosting/_lib/schemas';
import type { EventItem } from '@/app/events/_lib/schemas';
import type { Address } from '@/components/address/schemas';

export const lagos = { id: 3, name: 'Lagos', region: 'Lagos', country: 'Nigeria' };
export const london = { id: 1, name: 'London', region: 'England', country: 'United Kingdom' };

/** 18:00 to 23:00 in Lagos. */
export const event: EventItem = {
    id: 12,
    organization_id: null,
    organization_name: null,
    title: 'Afrobeats Night',
    description: 'Come along.',
    category: 'music',
    start_at: '2027-01-10T17:00:00Z',
    end_at: '2027-01-10T22:00:00Z',
    timezone: 'Africa/Lagos',
    location: {
        type: 'physical',
        web_url: null,
        country: 'Nigeria',
        state: 'Lagos State',
        city: 'Lagos',
        postcode: null,
        venue: 'Freedom Park',
        street: '1 Hospital Road',
        place: lagos,
        latitude: 6.449,
        longitude: 3.396,
    },
    cover_image_url: null,
    tickets_url: null,
    is_bookmarked: false,
    is_mine: true,
};

export const onlineEvent: EventItem = {
    ...event,
    start_at: '2027-07-10T17:00:00Z',
    end_at: '2027-07-10T18:00:00Z',
    timezone: 'Europe/London',
    location: {
        type: 'web',
        web_url: 'https://example.com/live',
        country: null,
        state: null,
        city: null,
        postcode: null,
        venue: null,
        street: null,
        place: null,
        latitude: null,
        longitude: null,
    },
};

export const values = (changes: Partial<EventFormValues> = {}): EventFormValues => ({ ...eventFormValues(event), ...changes });

export const mareHall: Address = {
    label: '12 Mare Street, London, E8 3RH, United Kingdom',
    venue: 'Mare Hall',
    street: '12 Mare Street',
    postcode: 'E8 3RH',
    state: 'England',
    place: london,
    place_is_nearest: false,
    latitude: 51.5361,
    longitude: -0.0573,
};

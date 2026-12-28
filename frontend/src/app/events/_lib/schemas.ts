import { z } from 'zod';

import { PlaceSchema } from '@/components/address/schemas';

import type { EventTimes } from './format';

/** Mirrors `EventCategory` in `backend/apps/events/models.py`. */
const CATEGORY_LABELS: Record<string, string> = {
    music: 'Music',
    food_drink: 'Food and drink',
    arts_culture: 'Arts and culture',
    community: 'Community',
    sports_fitness: 'Sports and fitness',
    business_networking: 'Business and networking',
    education_workshop: 'Education and workshops',
    other: 'Other',
};

/** Every category, in the order it is offered as a filter. */
export const CATEGORIES = Object.entries(CATEGORY_LABELS);

export function categoryLabel(value: string): string {
    return CATEGORY_LABELS[value] ?? value;
}

/** `EventDetailSerializer` in `backend/apps/events/serializers.py`. */
export const EventSchema = z.object({
    id: z.number().int(),
    organization_id: z.number().int().nullable(),
    organization_name: z.string().nullable(),
    title: z.string(),
    description: z.string(),
    category: z.string(),
    start_at: z.string().datetime({ offset: true }),
    end_at: z.string().datetime({ offset: true }),
    /** Where the event is, such as `Africa/Lagos`. The two times are exact moments. */
    timezone: z.string(),
    location: z.object({
        type: z.string(),
        web_url: z.string().nullable(),
        country: z.string().nullable(),
        state: z.string().nullable(),
        city: z.string().nullable(),
        postcode: z.string().nullable(),
        venue: z.string().nullable(),
        street: z.string().nullable(),
        /** The town in the standard list. */
        place: PlaceSchema.nullish(),
        /** Of the address that was chosen in the address search. */
        latitude: z.number().nullish(),
        longitude: z.number().nullish(),
    }),
    cover_image_url: z.string().nullable(),
    /** Null for an image from before images were resized. */
    cover_image_small_url: z.string().nullish(),
    tickets_url: z.string().nullable(),
    /** Whether the person who asks has bookmarked it. */
    is_bookmarked: z.boolean(),
    /** Whether it is the event of the person who asks, or of a business they own. Never true only for being staff. */
    is_mine: z.boolean(),
});

export type EventItem = z.infer<typeof EventSchema>;

/** `EventSummarySerializer`: what visitors who are not signed in may see. */
export const EventSummarySchema = z.object({
    id: z.number().int(),
    title: z.string(),
    category: z.string(),
    start_at: z.string().datetime({ offset: true }),
    end_at: z.string().datetime({ offset: true }),
    /** Where the event is, such as `Africa/Lagos`. The two times are exact moments. */
    timezone: z.string(),
    location_type: z.string(),
    country: z.string().nullable(),
    city: z.string().nullable(),
});

/** What the functions in `format.ts` need. */
export function eventTimes({ start_at, end_at, timezone, location }: EventItem): EventTimes {
    return { start_at, end_at, timezone, isOnline: location.type === 'web' };
}

/** The full address of an event at a place, a line each: venue, street, then town. */
export function eventAddress({ location }: EventItem): string[] {
    // Django repeats the town as the state when it knows no other, and a city can be its own country.
    const [state, country] = [location.state, location.country].map((name) => (name === location.city ? null : name));
    const town = [[location.city, location.postcode].filter(Boolean).join(' '), state, country];

    return [location.venue, location.street, town.filter(Boolean).join(', ')].filter((line): line is string => Boolean(line));
}

type Coordinates = { latitude?: number | null; longitude?: number | null };

/** The exact point on a map when it is known, otherwise a search for the address. Nothing is sent until the link is pressed. */
export function mapUrl(address: string[], { latitude, longitude }: Coordinates = {}): string {
    const hasPoint = typeof latitude === 'number' && typeof longitude === 'number';
    const query = hasPoint ? `${latitude},${longitude}` : address.join(', ');

    return `https://www.google.com/maps/search/?${new URLSearchParams({ api: '1', query })}`;
}

/** Where an event is, in one line. */
export function eventPlace({ location }: EventItem): string {
    return location.type === 'web' ? 'Online' : [location.city, location.country].filter(Boolean).join(', ');
}

export const EventListSchema = z.object({
    count: z.number().int(),
    next: z.string().nullable(),
    previous: z.string().nullable(),
    results: z.array(EventSchema),
});

/** `EventBookmarkSerializer`: what Django answers to a bookmark that was added or removed. */
export const BookmarkResultSchema = z.object({ is_bookmarked: z.boolean() });

/** `EventPlaceListSerializer`. */
export const EventPlaceListSchema = z.object({
    results: z.array(z.object({ country: z.string(), city: z.string() })),
});

export type EventPlace = z.infer<typeof EventPlaceListSchema>['results'][number];

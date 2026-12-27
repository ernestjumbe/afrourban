import { z } from 'zod';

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
    location: z.object({
        type: z.string(),
        web_url: z.string().nullable(),
        country: z.string().nullable(),
        state: z.string().nullable(),
        city: z.string().nullable(),
        postcode: z.string().nullable(),
        venue: z.string().nullable(),
        street: z.string().nullable(),
    }),
    cover_image_url: z.string().nullable(),
    tickets_url: z.string().nullable(),
    /** Whether the person who asks has bookmarked it. */
    is_bookmarked: z.boolean(),
});

export type EventItem = z.infer<typeof EventSchema>;

/** `EventSummarySerializer`: what visitors who are not signed in may see. */
export const EventSummarySchema = z.object({
    id: z.number().int(),
    title: z.string(),
    category: z.string(),
    start_at: z.string().datetime({ offset: true }),
    end_at: z.string().datetime({ offset: true }),
    location_type: z.string(),
    country: z.string().nullable(),
    city: z.string().nullable(),
});

/** The full address of an event at a place, a line each: venue, street, then town. */
export function eventAddress({ location }: EventItem): string[] {
    const town = [[location.city, location.postcode].filter(Boolean).join(' '), location.state, location.country];

    return [location.venue, location.street, town.filter(Boolean).join(', ')].filter((line): line is string => Boolean(line));
}

/** A map search for the address. Nothing is sent to the map site until the link is pressed. */
export function mapUrl(address: string[]): string {
    return `https://www.google.com/maps/search/?${new URLSearchParams({ api: '1', query: address.join(', ') })}`;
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

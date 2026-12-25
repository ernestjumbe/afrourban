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
    }),
    cover_image_url: z.string().nullable(),
    tickets_url: z.string().nullable(),
});

export type EventItem = z.infer<typeof EventSchema>;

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

import { z } from 'zod';

import { MemberSummarySchema } from '@/lib/members/schemas';

/* `backend/apps/notifications/serializers.py`. Server only; client components import types. */

const common = {
    id: z.number().int(),
    created_at: z.string().datetime({ offset: true }),
    is_read: z.boolean(),
};

/** Something a member did. */
const PeopleNewsSchema = z.object({
    ...common,
    kind: z.enum(['quiz_invite', 'follow_request', 'request_accepted', 'new_follower']),
    actor: MemberSummarySchema,
    event: z.null(),
    /** These three are null unless it is an invite. The code is only there while the game can be joined. */
    quiz_title: z.string().nullable(),
    invite_state: z.enum(['open', 'started', 'over']).nullable(),
    game_code: z.string().nullable(),
});

/** The street, the postcode and the web address are only on the event's own page. */
const EventPlaceSchema = z.object({
    type: z.string(),
    venue: z.string().nullable(),
    city: z.string().nullable(),
    country: z.string().nullable(),
});

const EventFactsSchema = z.object({
    title: z.string(),
    start_at: z.string().datetime({ offset: true }),
    end_at: z.string().datetime({ offset: true }),
    /** The one the event had at that moment. */
    timezone: z.string(),
    place: EventPlaceSchema,
});

/** News about an event never says who caused it. */
const eventCommon = { ...common, actor: z.null(), quiz_title: z.null(), invite_state: z.null(), game_code: z.null() };

const EventChangedSchema = z.object({
    ...eventCommon,
    kind: z.literal('event_changed'),
    event: z.object({
        id: z.number().int(),
        category: z.string(),
        changed: z.array(z.enum(['title', 'time', 'place'])),
        old: EventFactsSchema,
        new: EventFactsSchema,
    }),
});

const EventRemovedSchema = z.object({
    ...eventCommon,
    kind: z.literal('event_removed'),
    event: z.object({
        id: z.null(),
        category: z.null(),
        changed: z.array(z.never()),
        old: EventFactsSchema.extend({ place: z.null() }),
        new: z.null(),
    }),
});

const NotificationSchema = z.discriminatedUnion('kind', [PeopleNewsSchema, EventChangedSchema, EventRemovedSchema]);

export type PeopleNews = z.infer<typeof PeopleNewsSchema>;
export type EventChanged = z.infer<typeof EventChangedSchema>;
export type EventRemoved = z.infer<typeof EventRemovedSchema>;
export type EventNewsItem = EventChanged | EventRemoved;
export type NotificationItem = PeopleNews | EventNewsItem;

export const NotificationListSchema = z.object({
    count: z.number().int(),
    next: z.string().nullable(),
    previous: z.string().nullable(),
    results: z.array(NotificationSchema),
});

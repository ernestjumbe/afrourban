import { cache } from 'react';
import type { z } from 'zod';

import { djangoPublicGet } from '@/lib/api/django-client';
import type { ShareItem } from '@/lib/share/metadata';

import { formatEventHeadline } from './format';
import { EventSummarySchema } from './schemas';

type EventSummary = z.infer<typeof EventSummarySchema>;

/** What anyone may see of an event. The page and its tags share one request. */
export const getPublicEvent = cache((eventId: number) => djangoPublicGet(`/events/${eventId}/summary/`, EventSummarySchema));

export function eventSummaryPlace(event: EventSummary): string {
    return event.location_type === 'web' ? 'Online' : [event.city, event.country].filter(Boolean).join(', ');
}

export function eventShare(event: EventSummary): ShareItem {
    const ended = new Date(event.end_at) <= new Date() ? 'This event has ended' : '';

    return {
        title: event.title,
        text: [formatEventHeadline(event.start_at, event.end_at), eventSummaryPlace(event), ended].filter(Boolean).join('. '),
        action: 'See this event',
    };
}

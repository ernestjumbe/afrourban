import type { EventChanged, EventRemoved } from '@/app/notifications/_lib/schemas';

type Facts = EventChanged['event']['new'];
type Changed = EventChanged['event']['changed'];

const NEWS = { created_at: '2026-12-26T12:00:00Z', is_read: true, actor: null, quiz_title: null, invite_state: null, game_code: null } as const;

export const facts = (changes: Partial<Facts> = {}): Facts => ({
    title: 'Afrobeats Night',
    start_at: '2027-01-09T18:00:00Z',
    end_at: '2027-01-09T22:00:00Z',
    timezone: 'Europe/London',
    place: { type: 'physical', venue: null, city: 'Leeds', country: 'United Kingdom' },
    ...changes,
});

/** `before` and `after` are what differs from `facts()`. */
export function changedEvent(id: number, changed: Changed, before: Partial<Facts>, after: Partial<Facts> = {}, isRead = true): EventChanged {
    return { ...NEWS, id, kind: 'event_changed', is_read: isRead, event: { id: 12, category: 'music', changed, old: facts(before), new: facts(after) } };
}

export function removedEvent(id: number, title = 'Jollof workshop'): EventRemoved {
    return {
        ...NEWS,
        id,
        kind: 'event_removed',
        event: {
            id: null,
            category: null,
            changed: [],
            // Half past midnight on Sunday in Lagos.
            old: { title, start_at: '2027-01-16T23:30:00Z', end_at: '2027-01-17T02:00:00Z', timezone: 'Africa/Lagos', place: null },
            new: null,
        },
    };
}

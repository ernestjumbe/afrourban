import { describe, expect, it } from 'vitest';

import { NotificationListSchema, type PeopleNews } from '@/app/notifications/_lib/schemas';

import { listOf, member } from '../members/fixtures';
import { changedEvent, removedEvent } from './fixtures';

const people = (kind: PeopleNews['kind']): PeopleNews => ({
    id: 1,
    kind,
    created_at: '2026-12-26T12:00:00Z',
    is_read: false,
    actor: member(),
    event: null,
    quiz_title: null,
    invite_state: null,
    game_code: null,
});
const accepts = (item: unknown) => NotificationListSchema.safeParse(listOf([item])).success;

describe('NotificationListSchema', () => {
    it.each([
        people('quiz_invite'),
        people('follow_request'),
        people('request_accepted'),
        people('new_follower'),
        changedEvent(2, ['time', 'place'], {}),
        removedEvent(3),
    ])('accepts $kind', (item) => {
        expect(NotificationListSchema.parse(listOf([item])).results).toEqual([item]);
    });

    it('refuses news about an event without the event, and news about people without a person', () => {
        expect(accepts({ ...changedEvent(2, ['time'], {}), event: null })).toBe(false);
        expect(accepts({ ...removedEvent(3), event: null })).toBe(false);
        expect(accepts({ ...people('new_follower'), actor: null })).toBe(false);
    });

    it('refuses a changed event without the new facts', () => {
        const item = changedEvent(2, ['time'], {});

        expect(accepts({ ...item, event: { ...item.event, new: null } })).toBe(false);
    });
});

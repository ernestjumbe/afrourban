import { z } from 'zod';

import { MemberSummarySchema } from '@/lib/members/schemas';

/* `backend/apps/notifications/serializers.py`. Server only; client components import types. */

const NotificationSchema = z.object({
    id: z.number().int(),
    kind: z.enum(['quiz_invite', 'follow_request', 'request_accepted', 'new_follower']),
    created_at: z.string().datetime({ offset: true }),
    is_read: z.boolean(),
    actor: MemberSummarySchema,
    /** These three are null unless it is an invite. The code is only there while the game can be joined. */
    quiz_title: z.string().nullable(),
    invite_state: z.enum(['open', 'started', 'over']).nullable(),
    game_code: z.string().nullable(),
});

export type NotificationItem = z.infer<typeof NotificationSchema>;

export const NotificationListSchema = z.object({
    count: z.number().int(),
    next: z.string().nullable(),
    previous: z.string().nullable(),
    results: z.array(NotificationSchema),
});

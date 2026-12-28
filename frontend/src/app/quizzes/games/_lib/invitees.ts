import { z } from 'zod';

import { publicMediaUrl } from '@/lib/api/media';

/* The answers about invites: `backend/apps/quizzes/game_invite_serializers.py`. Server only; clients import types. */

const InviteStateSchema = z.enum(['can_invite', 'invited', 'in_game']);

export type InviteState = z.infer<typeof InviteStateSchema>;

const InviteeSchema = z.object({
    username: z.string(),
    name: z.string(),
    avatar: z.string().nullable().transform(publicMediaUrl),
    avatar_small: z.string().nullable().transform(publicMediaUrl),
    invite_state: InviteStateSchema,
});

export type Invitee = z.infer<typeof InviteeSchema>;

export const InviteeListSchema = z.object({ next: z.string().nullable(), results: z.array(InviteeSchema) });
export const InviteResultSchema = z.object({ invite_state: InviteStateSchema });

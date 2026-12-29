import { z } from 'zod';

import { publicMediaUrl } from '@/lib/api/media';
import { QuizTagSchema } from '@/lib/quiz-tag';

/*
 * The answers of the members API: `backend/apps/members/serializers.py`.
 * Server only, because of `publicMediaUrl`. Client components import types.
 */

/** Null when the viewer has no profile page, as staff: then there is nothing to follow with. */
const FollowStateSchema = z.enum(['none', 'requested', 'following', 'self']);

export type FollowState = z.infer<typeof FollowStateSchema>;

const avatar = z.string().nullable().transform(publicMediaUrl);

export const MemberSummarySchema = z.object({
    username: z.string(),
    name: z.string(),
    avatar,
    /** Null for a picture from before images were resized. */
    avatar_small: avatar,
    /** The privacy in force: following then needs approval. */
    is_private: z.boolean(),
    follow_state: FollowStateSchema.nullable(),
});

export type MemberSummary = z.infer<typeof MemberSummarySchema>;

export const QuizRowSchema = z.object({
    quiz_id: z.number().int(),
    title: z.string(),
    tags: z.array(QuizTagSchema),
    best_correct: z.number().int(),
    best_total: z.number().int(),
    last_played_at: z.string().datetime({ offset: true }),
    best_place: z.number().int().nullable(),
    best_place_of: z.number().int().nullable(),
});

export type QuizRow = z.infer<typeof QuizRowSchema>;

function pageOf<T extends z.ZodTypeAny>(item: T) {
    return z.object({ count: z.number().int(), next: z.string().nullable(), previous: z.string().nullable(), results: z.array(item) });
}

export const MemberListSchema = pageOf(MemberSummarySchema);
export const QuizRowListSchema = pageOf(QuizRowSchema);

const QuizPartSchema = z.object({ count: z.number().int(), results: z.array(QuizRowSchema) }).nullable();
const PeoplePartSchema = z.object({ count: z.number().int(), results: z.array(MemberSummarySchema) }).nullable();

/** The four switches that decide which parts others see. */
const PartSettingsSchema = z.object({
    show_solo_quizzes: z.boolean(),
    show_group_quizzes: z.boolean(),
    show_following: z.boolean(),
    show_followers: z.boolean(),
});

export type PartSetting = keyof z.infer<typeof PartSettingsSchema>;

/** A profile as the viewer may see it. What is hidden is null. */
export const MemberProfileSchema = MemberSummarySchema.extend({
    bio: z.string().nullable(),
    solo_quizzes: QuizPartSchema,
    group_quizzes: QuizPartSchema,
    following: PeoplePartSchema,
    followers: PeoplePartSchema,
    /** Only on one's own profile. */
    settings: PartSettingsSchema.nullable(),
});

export type MemberProfile = z.infer<typeof MemberProfileSchema>;

export const PrivacySchema = PartSettingsSchema.extend({
    username: z.string(),
    is_private: z.boolean(),
    /** Under 18, or without a date of birth: the profile stays private. */
    is_locked: z.boolean(),
    follower_count: z.number().int(),
    request_count: z.number().int(),
});

export type Privacy = z.infer<typeof PrivacySchema>;

export const FollowResultSchema = z.object({ follow_state: FollowStateSchema });

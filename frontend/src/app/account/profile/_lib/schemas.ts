import { z } from 'zod';

import { OptionalDateOfBirthSchema } from '@/lib/date-of-birth';

// Profile form rules, mirroring `ProfileInputSerializer` in
// backend/apps/profiles/serializers.py. Client + server safe.

export const DISPLAY_NAME_MAX = 100;
export const BIO_MAX = 500;
export const PHONE_NUMBER_MAX = 20;

/** The editable fields, in form order. `preferences` is not edited here (FR-11). */
export const PROFILE_FIELDS = ['display_name', 'bio', 'phone_number', 'date_of_birth'] as const;

export type ProfileField = (typeof PROFILE_FIELDS)[number];

export const ProfileInputSchema = z.object({
    display_name: z
        .string()
        .trim()
        .max(DISPLAY_NAME_MAX, `Display name must be ${DISPLAY_NAME_MAX} characters or fewer.`),
    bio: z.string().max(BIO_MAX, `Bio must be ${BIO_MAX} characters or fewer.`),
    phone_number: z
        .string()
        .trim()
        .max(PHONE_NUMBER_MAX, `Phone number must be ${PHONE_NUMBER_MAX} characters or fewer.`),
    /** Only sent while none is set: it can be set once (FR-56). */
    date_of_birth: OptionalDateOfBirthSchema,
});

export type ProfileInput = z.infer<typeof ProfileInputSchema>;

/**
 * `GET /profiles/me/` response (`ProfileOutputSerializer`). `email` may be
 * absent or null after email-visibility redaction; unknown fields are ignored.
 * No transforms, so input and output types match `djangoGet`'s `ZodType<T>`.
 */
export const ProfileSchema = z.object({
    user_id: z.number(),
    email: z.string().nullish(),
    display_name: z.string(),
    bio: z.string(),
    avatar: z.string().nullable(),
    avatar_small: z.string().nullish(),
    phone_number: z.string(),
    date_of_birth: z.string().nullable(),
    age: z.number().nullable(),
    age_verification_status: z.string(),
    age_verified_at: z.string().nullable(),
    preferences: z.record(z.unknown()).nullish(),
    created_at: z.string(),
    updated_at: z.string(),
});

export type Profile = z.infer<typeof ProfileSchema>;

/** `POST /profiles/me/avatar/` response (`AvatarOutputSerializer`). */
export const AvatarResponseSchema = z.object({
    avatar: z.string().nullable(),
    avatar_small: z.string().nullish(),
    message: z.string().optional(),
});

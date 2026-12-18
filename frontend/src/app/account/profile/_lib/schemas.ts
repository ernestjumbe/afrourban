import { z } from 'zod';

// Profile form rules, mirroring `ProfileInputSerializer` in
// backend/apps/profiles/serializers.py. Client + server safe.

export const DISPLAY_NAME_MAX = 100;
export const BIO_MAX = 500;
export const PHONE_NUMBER_MAX = 20;

/** Backend rule: `date.today() - timedelta(days=120 * 365)`. */
const MAX_AGE_DAYS = 120 * 365;
const DAY_MS = 24 * 60 * 60 * 1000;

export const DOB_FORMAT_MESSAGE = 'Enter a date in YYYY-MM-DD format.';
export const DOB_FUTURE_MESSAGE = 'Date of birth cannot be in the future.';
export const DOB_TOO_OLD_MESSAGE = 'Date of birth cannot be more than 120 years ago.';

/** The editable fields, in form order. `preferences` is not edited here (FR-11). */
export const PROFILE_FIELDS = ['display_name', 'bio', 'phone_number', 'date_of_birth'] as const;

export type ProfileField = (typeof PROFILE_FIELDS)[number];

function pad(value: number): string {
    return String(value).padStart(2, '0');
}

/** A local calendar date as `YYYY-MM-DD`, matching Django's `date.today()`. */
export function toIsoDate(date: Date): string {
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

/** Parse `YYYY-MM-DD` as a UTC date, rejecting impossible dates such as 2023-02-30. */
function parseIsoDate(value: string): Date | null {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);

    if (!match) {
        return null;
    }

    const [year, month, day] = [Number(match[1]), Number(match[2]), Number(match[3])];
    const date = new Date(Date.UTC(year, month - 1, day));

    return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day ? date : null;
}

/** Earliest accepted date of birth for a given "today" (`YYYY-MM-DD`). */
export function earliestDateOfBirth(today: string): string {
    const todayDate = parseIsoDate(today) ?? new Date();

    return new Date(todayDate.getTime() - MAX_AGE_DAYS * DAY_MS).toISOString().slice(0, 10);
}

/**
 * Date of birth: an empty value clears it (`null`); otherwise a real
 * `YYYY-MM-DD` date, not in the future and not more than 120 years ago.
 */
export const DateOfBirthSchema = z
    .string()
    .trim()
    .transform((value, ctx): string | null => {
        if (value === '') {
            return null;
        }

        if (!parseIsoDate(value)) {
            ctx.addIssue({ code: z.ZodIssueCode.custom, message: DOB_FORMAT_MESSAGE });
            return z.NEVER;
        }

        const today = toIsoDate(new Date());

        if (value > today) {
            ctx.addIssue({ code: z.ZodIssueCode.custom, message: DOB_FUTURE_MESSAGE });
            return z.NEVER;
        }

        if (value < earliestDateOfBirth(today)) {
            ctx.addIssue({ code: z.ZodIssueCode.custom, message: DOB_TOO_OLD_MESSAGE });
            return z.NEVER;
        }

        return value;
    });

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
    date_of_birth: DateOfBirthSchema,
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
    message: z.string().optional(),
});

const AGE_STATUS_LABELS: Record<string, string> = {
    unverified: 'Not provided',
    self_declared: 'Self-declared',
    pending: 'Verification pending',
    verified: 'Verified',
    failed: 'Verification failed',
};

/**
 * Human label for `age_verification_status`. A self-declared date of birth is
 * never described as verified (FR-9).
 */
export function ageStatusLabel(status: string): string {
    return AGE_STATUS_LABELS[status] ?? 'Not provided';
}

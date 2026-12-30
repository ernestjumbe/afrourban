import { z } from 'zod';

// Date of birth rules, mirroring backend/apps/profiles/age.py and
// `NewAccountDateOfBirthMixin` in backend/apps/users/serializers.py.
// Client + server safe. Django checks everything again.

export const MINIMUM_AGE = 13;
export const ADULT_AGE = 18;
/** In Denmark, the age at which someone can consent to online services themselves. */
export const ANALYTICS_CONSENT_AGE = 15;

/** Backend rule: `date.today() - timedelta(days=120 * 365)`. */
const MAX_AGE_DAYS = 120 * 365;
const DAY_MS = 24 * 60 * 60 * 1000;

export const DOB_REQUIRED_MESSAGE = 'Enter your date of birth.';
export const DOB_FORMAT_MESSAGE = 'Enter a date in YYYY-MM-DD format.';
export const DOB_FUTURE_MESSAGE = 'Date of birth cannot be in the future.';
export const DOB_TOO_OLD_MESSAGE = 'Date of birth cannot be more than 120 years ago.';
export const DOB_TOO_YOUNG_MESSAGE = `You must be at least ${MINIMUM_AGE} to have an account.`;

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
 * The latest date of birth of someone who is `age` years old on `today`. When
 * today is 29 February and that day does not exist `age` years earlier, it is
 * 28 February: whoever was born on 1 March has their birthday tomorrow.
 */
export function latestDateOfBirth(age: number, today: string): string {
    const year = String(Number(today.slice(0, 4)) - age).padStart(4, '0');
    const sameDay = `${year}${today.slice(4)}`;

    return parseIsoDate(sameDay) ? sameDay : `${year}-02-28`;
}

/** Why a date of birth cannot be used, or `null` when it can. */
function dateOfBirthProblem(value: string): string | null {
    if (!parseIsoDate(value)) {
        return DOB_FORMAT_MESSAGE;
    }

    const today = toIsoDate(new Date());

    if (value > today) {
        return DOB_FUTURE_MESSAGE;
    }

    if (value < earliestDateOfBirth(today)) {
        return DOB_TOO_OLD_MESSAGE;
    }

    return value > latestDateOfBirth(MINIMUM_AGE, today) ? DOB_TOO_YOUNG_MESSAGE : null;
}

function checkDateOfBirth(value: string, ctx: z.RefinementCtx) {
    const problem = value === '' ? null : dateOfBirthProblem(value);

    if (problem) {
        ctx.addIssue({ code: z.ZodIssueCode.custom, message: problem });
    }
}

/** For a new account: required, a real date, and at least 13 years ago. */
export const RequiredDateOfBirthSchema = z
    .string({ invalid_type_error: DOB_REQUIRED_MESSAGE, required_error: DOB_REQUIRED_MESSAGE })
    .trim()
    .min(1, DOB_REQUIRED_MESSAGE)
    .superRefine(checkDateOfBirth);

/** For an existing account: the same rules, but it may be left empty (`undefined`). */
export const OptionalDateOfBirthSchema = z
    .string()
    .trim()
    .superRefine(checkDateOfBirth)
    .transform((value): string | undefined => value || undefined);

const LONG_DATE = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

/** "17 May 1990" for a `YYYY-MM-DD` date. */
export function formatDateOfBirth(value: string): string {
    const date = parseIsoDate(value);

    return date ? LONG_DATE.format(date) : value;
}

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
    ageStatusLabel,
    DOB_FORMAT_MESSAGE,
    DOB_FUTURE_MESSAGE,
    DOB_TOO_OLD_MESSAGE,
    earliestDateOfBirth,
    ProfileInputSchema,
    ProfileSchema,
} from '@/app/account/profile/_lib/schemas';

const valid = { display_name: 'Ada', bio: 'Hello', phone_number: '+2348000000000', date_of_birth: '1990-05-01' };

function errorsFor(input: Record<string, string>) {
    const result = ProfileInputSchema.safeParse(input);
    return result.success ? {} : result.error.flatten().fieldErrors;
}

describe('ProfileInputSchema', () => {
    beforeEach(() => {
        vi.useFakeTimers();
        vi.setSystemTime(new Date(2026, 11, 17, 12, 0, 0));
    });

    afterEach(() => {
        vi.useRealTimers();
    });

    it('accepts valid input', () => {
        expect(ProfileInputSchema.parse(valid)).toEqual(valid);
    });

    it('accepts all-empty input and turns an empty date of birth into null', () => {
        expect(ProfileInputSchema.parse({ display_name: '', bio: '', phone_number: '', date_of_birth: '' })).toEqual({
            display_name: '',
            bio: '',
            phone_number: '',
            date_of_birth: null,
        });
    });

    it.each([
        ['display_name', 100],
        ['bio', 500],
        ['phone_number', 20],
    ] as const)('limits %s to %i characters', (field, max) => {
        expect(errorsFor({ ...valid, [field]: 'a'.repeat(max) })[field]).toBeUndefined();
        expect(errorsFor({ ...valid, [field]: 'a'.repeat(max + 1) })[field]?.[0]).toMatch(`${max} characters or fewer`);
    });

    it('accepts today and rejects a future date of birth', () => {
        expect(errorsFor({ ...valid, date_of_birth: '2026-12-17' }).date_of_birth).toBeUndefined();
        expect(errorsFor({ ...valid, date_of_birth: '2026-12-18' }).date_of_birth).toEqual([DOB_FUTURE_MESSAGE]);
    });

    it('rejects a date of birth more than 120 years (120 * 365 days) ago', () => {
        const earliest = earliestDateOfBirth('2026-12-17');
        // Same as Python: date(2026, 12, 17) - timedelta(days=120 * 365).
        expect(earliest).toBe('1907-01-16');
        expect(errorsFor({ ...valid, date_of_birth: earliest }).date_of_birth).toBeUndefined();

        const dayBefore = new Date(`${earliest}T00:00:00Z`);
        dayBefore.setUTCDate(dayBefore.getUTCDate() - 1);
        expect(errorsFor({ ...valid, date_of_birth: dayBefore.toISOString().slice(0, 10) }).date_of_birth).toEqual([
            DOB_TOO_OLD_MESSAGE,
        ]);
    });

    it.each(['17/12/1990', '1990-13-01', '2023-02-30', 'nope'])('rejects malformed date %s', (value) => {
        expect(errorsFor({ ...valid, date_of_birth: value }).date_of_birth).toEqual([DOB_FORMAT_MESSAGE]);
    });
});

describe('ProfileSchema', () => {
    const response = {
        user_id: 4,
        email: 'ada@example.com',
        display_name: 'Ada',
        bio: '',
        avatar: null,
        phone_number: '',
        date_of_birth: null,
        age: null,
        age_verification_status: 'unverified',
        age_verified_at: null,
        preferences: {},
        created_at: '2026-01-01T00:00:00Z',
        updated_at: '2026-01-01T00:00:00Z',
    };

    it('parses the owner response', () => {
        expect(ProfileSchema.parse(response)).toMatchObject({ user_id: 4, email: 'ada@example.com' });
    });

    it('tolerates a redacted email', () => {
        const { email: _email, ...withoutEmail } = response;
        expect(ProfileSchema.safeParse(withoutEmail).success).toBe(true);
        expect(ProfileSchema.safeParse({ ...response, email: null }).success).toBe(true);
    });
});

describe('ageStatusLabel', () => {
    it('never calls a self-declared age verified', () => {
        expect(ageStatusLabel('self_declared')).toBe('Self-declared');
        expect(ageStatusLabel('unverified')).toBe('Not provided');
        expect(ageStatusLabel('something_new')).toBe('Not provided');
    });
});

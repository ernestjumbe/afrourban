import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
    DOB_REQUIRED_MESSAGE,
    DOB_TOO_YOUNG_MESSAGE,
    formatDateOfBirth,
    latestDateOfBirth,
    OptionalDateOfBirthSchema,
    RequiredDateOfBirthSchema,
} from '@/lib/date-of-birth';

describe('latestDateOfBirth', () => {
    // The same cases as backend/apps/profiles/tests/test_age_and_privacy.py.
    it.each([
        [18, '2026-12-26', '2008-12-26'],
        [13, '2026-12-26', '2013-12-26'],
        [18, '2028-02-29', '2010-02-28'],
        [20, '2028-02-29', '2008-02-29'],
    ])('for age %i on %s is %s', (age, today, expected) => {
        expect(latestDateOfBirth(age, today)).toBe(expected);
    });
});

describe('date of birth schemas', () => {
    beforeEach(() => {
        vi.useFakeTimers();
        vi.setSystemTime(new Date(2028, 1, 29, 12, 0, 0));
    });

    afterEach(() => {
        vi.useRealTimers();
    });

    it('refuses under 13, also when today is 29 February', () => {
        expect(RequiredDateOfBirthSchema.safeParse('2015-02-28').success).toBe(true);
        expect(RequiredDateOfBirthSchema.safeParse('2015-03-01').error?.issues[0].message).toBe(DOB_TOO_YOUNG_MESSAGE);
    });

    it('is required for a new account and optional for an existing one', () => {
        expect(RequiredDateOfBirthSchema.safeParse(' ').error?.issues.map((issue) => issue.message)).toEqual([
            DOB_REQUIRED_MESSAGE,
        ]);
        expect(OptionalDateOfBirthSchema.parse(' ')).toBeUndefined();
        expect(OptionalDateOfBirthSchema.safeParse('2015-03-01').success).toBe(false);
    });
});

describe('formatDateOfBirth', () => {
    it('writes the date out', () => {
        expect(formatDateOfBirth('1990-05-01')).toBe('1 May 1990');
    });
});

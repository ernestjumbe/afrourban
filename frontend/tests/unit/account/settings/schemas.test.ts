import { describe, expect, it } from 'vitest';

import { formatChangeDate, readableCooldownMessage, splitFieldErrors } from '@/app/account/settings/_lib/format';
import { PasswordChangeInputSchema, UsernameInputSchema } from '@/app/account/settings/_lib/schemas';

function usernameErrors(username: string): string[] {
    const result = UsernameInputSchema.safeParse({ username });

    return result.success ? [] : (result.error.flatten().fieldErrors.username ?? []);
}

describe('UsernameInputSchema', () => {
    it.each(['abc', 'a'.repeat(30), 'ada_lovelace', 'ada.l', '_ada', 'a1_.', 'A12'])('accepts %s', (username) => {
        expect(usernameErrors(username)).toEqual([]);
    });

    it('enforces the 3–30 character boundaries', () => {
        expect(usernameErrors('ab')).toContain('Username must be at least 3 characters.');
        expect(usernameErrors('a'.repeat(31))).toContain('Username must be at most 30 characters.');
    });

    it('requires a value', () => {
        expect(usernameErrors('   ')).toContain('Enter a username.');
    });

    it('trims surrounding whitespace like the backend', () => {
        expect(UsernameInputSchema.parse({ username: '  ada  ' })).toEqual({ username: 'ada' });
    });

    it('requires at least one letter', () => {
        expect(usernameErrors('123_.')).toContain('Username must contain at least one letter.');
    });

    it("rejects a leading '.'", () => {
        expect(usernameErrors('.ada')).toContain("Username cannot start with '.'.");
    });

    it.each(['ada lovelace', 'ada-l', 'adé', 'ada@x'])('rejects disallowed characters in %s', (username) => {
        expect(usernameErrors(username)).toContain("Use only letters, numbers, '_' or '.'.");
    });
});

describe('PasswordChangeInputSchema', () => {
    const valid = { old_password: 'old-secret', new_password: 'n3w-s3cret!', new_password_confirm: 'n3w-s3cret!' };

    function errors(input: Record<string, string>) {
        const result = PasswordChangeInputSchema.safeParse(input);

        return result.success ? {} : result.error.flatten().fieldErrors;
    }

    it('accepts matching passwords of at least 8 characters', () => {
        expect(PasswordChangeInputSchema.safeParse(valid).success).toBe(true);
        expect(errors({ ...valid, new_password: '12345678', new_password_confirm: '12345678' })).toEqual({});
    });

    it('requires the current password', () => {
        expect(errors({ ...valid, old_password: '' }).old_password).toEqual(['Enter your current password.']);
    });

    it('enforces the minimum length', () => {
        expect(errors({ ...valid, new_password: '1234567', new_password_confirm: '1234567' }).new_password).toEqual([
            'New password must be at least 8 characters.',
        ]);
    });

    it('reports a mismatch on new_password_confirm', () => {
        const result = errors({ ...valid, new_password_confirm: 'something-else' });

        expect(result.new_password_confirm).toEqual(['Passwords do not match.']);
        expect(result.new_password).toBeUndefined();
    });

    it('does not trim passwords', () => {
        expect(PasswordChangeInputSchema.parse({ ...valid, old_password: ' padded ' }).old_password).toBe(' padded ');
    });
});

describe('settings formatting helpers', () => {
    it('formats dates readably in UTC', () => {
        expect(formatChangeDate('2026-12-24T23:30:00+00:00')).toBe('24 December 2026');
        expect(formatChangeDate('not a date')).toBeNull();
    });

    it('rewrites the backend cooldown message and falls back when it has no date', () => {
        expect(readableCooldownMessage('Username can be changed again at 2026-12-24T09:15:30.123456+00:00.')).toBe(
            'You can change your username again on 24 December 2026.',
        );
        expect(readableCooldownMessage('Try later.')).toBe('Try later.');
    });

    it('splits known field errors from the rest', () => {
        expect(splitFieldErrors({ username: ['Taken.'], non_field_errors: ['Nope.'] }, ['username'])).toEqual({
            fieldErrors: { username: ['Taken.'] },
            other: ['Nope.'],
        });
    });
});

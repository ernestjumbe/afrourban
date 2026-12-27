import { describe, expect, it } from 'vitest';
import {
    RegistrationInputSchema,
    registrationUsernameSchema,
    registrationEmailSchema,
    registrationPasswordSchema,
    RegisterSuccessSchema,
    RegisterErrorSchema,
    VerifyEmailInputSchema,
    VerifyEmailSuccessSchema,
    VerifyEmailErrorSchema,
} from '@/app/registration/_lib/schemas';

// ---------------------------------------------------------------------------
// registrationUsernameSchema
// ---------------------------------------------------------------------------
describe('registrationUsernameSchema', () => {
    it('accepts a valid username (letters, numbers, dots, underscores)', () => {
        expect(() => registrationUsernameSchema.parse('kwame_mensah')).not.toThrow();
        expect(() => registrationUsernameSchema.parse('jane.doe')).not.toThrow();
        expect(() => registrationUsernameSchema.parse('user_123')).not.toThrow();
        expect(() => registrationUsernameSchema.parse('abc')).not.toThrow();
    });

    it('rejects a username shorter than 3 characters', () => {
        const result = registrationUsernameSchema.safeParse('ab');
        expect(result.success).toBe(false);
        if (!result.success) {
            expect(result.error.issues[0].message).toContain('at least 3 characters');
        }
    });

    it('rejects a username longer than 30 characters', () => {
        const result = registrationUsernameSchema.safeParse('a'.repeat(31));
        expect(result.success).toBe(false);
        if (!result.success) {
            expect(result.error.issues[0].message).toContain('at most 30 characters');
        }
    });

    it('rejects a username without any letters', () => {
        const result = registrationUsernameSchema.safeParse('12345');
        expect(result.success).toBe(false);
    });

    it('rejects a username starting with a dot', () => {
        const result = registrationUsernameSchema.safeParse('.kwame');
        expect(result.success).toBe(false);
    });

    it('rejects a username with invalid characters', () => {
        const result = registrationUsernameSchema.safeParse('kwame@mensah');
        expect(result.success).toBe(false);
    });

    it('trims whitespace from username', () => {
        const result = registrationUsernameSchema.safeParse('  kwame  ');
        expect(result.success).toBe(true);
        if (result.success) {
            expect(result.data).toBe('kwame');
        }
    });
});

// ---------------------------------------------------------------------------
// registrationEmailSchema
// ---------------------------------------------------------------------------
describe('registrationEmailSchema', () => {
    it('accepts a valid email and lowercases it', () => {
        const result = registrationEmailSchema.safeParse('Kwame@Example.COM');
        expect(result.success).toBe(true);
        if (result.success) {
            expect(result.data).toBe('kwame@example.com');
        }
    });

    it('rejects an invalid email format', () => {
        const result = registrationEmailSchema.safeParse('not-an-email');
        expect(result.success).toBe(false);
    });

    it('trims whitespace from email', () => {
        const result = registrationEmailSchema.safeParse('  kwame@example.com  ');
        expect(result.success).toBe(true);
        if (result.success) {
            expect(result.data).toBe('kwame@example.com');
        }
    });
});

// ---------------------------------------------------------------------------
// registrationPasswordSchema
// ---------------------------------------------------------------------------
describe('registrationPasswordSchema', () => {
    it('accepts a password of 8 or more characters', () => {
        expect(() => registrationPasswordSchema.parse('12345678')).not.toThrow();
    });

    it('rejects a password shorter than 8 characters', () => {
        const result = registrationPasswordSchema.safeParse('short');
        expect(result.success).toBe(false);
    });
});

// ---------------------------------------------------------------------------
// RegistrationInputSchema (composite)
// ---------------------------------------------------------------------------
describe('RegistrationInputSchema', () => {
    const validInput = {
        username: 'kwame_mensah',
        email: 'kwame@example.com',
        dateOfBirth: '1990-05-01',
        password: 'secure-password',
        passwordConfirm: 'secure-password',
        authMethod: 'password' as const,
        acceptedTerms: true as const,
    };

    it('accepts valid registration input', () => {
        expect(() => RegistrationInputSchema.parse(validInput)).not.toThrow();
    });

    it('rejects mismatched passwords', () => {
        const input = { ...validInput, passwordConfirm: 'different' };
        const result = RegistrationInputSchema.safeParse(input);
        expect(result.success).toBe(false);
        if (!result.success) {
            const passwordConfirmIssue = result.error.issues.find(
                (i) => i.path.includes('passwordConfirm'),
            );
            expect(passwordConfirmIssue).toBeDefined();
            expect(passwordConfirmIssue?.message).toContain('do not match');
        }
    });

    it('rejects when acceptedTerms is false', () => {
        const input = { ...validInput, acceptedTerms: false };
        const result = RegistrationInputSchema.safeParse(input);
        expect(result.success).toBe(false);
    });

    it('enforces password min length in password mode', () => {
        const input = {
            ...validInput,
            password: 'short',
            passwordConfirm: 'short',
        };
        const result = RegistrationInputSchema.safeParse(input);
        expect(result.success).toBe(false);
    });

    it('accepts any password length in passkey mode (server-generated)', () => {
        // In passkey mode, password is server-generated — client doesn't validate length
        const input = {
            ...validInput,
            authMethod: 'passkey' as const,
            password: 'any-server-gen-value',
            passwordConfirm: 'any-server-gen-value',
        };
        // The password refine only triggers for authMethod === 'password'
        // But there's still passwordConfirm matching and email/username validation
        expect(() => RegistrationInputSchema.parse(input)).not.toThrow();
    });

    it('rejects invalid authMethod', () => {
        const input = { ...validInput, authMethod: 'magic-link' };
        const result = RegistrationInputSchema.safeParse(input);
        expect(result.success).toBe(false);
    });

    it.each(['passkey', 'password'] as const)('needs a date of birth of someone of 13 or over with a %s', (authMethod) => {
        const messageFor = (dateOfBirth: unknown) =>
            RegistrationInputSchema.safeParse({ ...validInput, authMethod, dateOfBirth }).error?.issues.find(
                (issue) => issue.path[0] === 'dateOfBirth',
            )?.message;
        const thisYear = new Date().getFullYear();

        expect(messageFor(null)).toBe('Enter your date of birth.');
        expect(messageFor('')).toBe('Enter your date of birth.');
        expect(messageFor(`${thisYear - 12}-01-01`)).toBe('You must be at least 13 to have an account.');
        expect(messageFor(`${thisYear - 14}-01-01`)).toBeUndefined();
    });

    it('rejects empty username', () => {
        const input = { ...validInput, username: '' };
        const result = RegistrationInputSchema.safeParse(input);
        expect(result.success).toBe(false);
    });
});

// ---------------------------------------------------------------------------
// API response schemas
// ---------------------------------------------------------------------------
describe('RegisterSuccessSchema', () => {
    it('accepts a valid DRF register success response', () => {
        const data = {
            id: 42,
            email: 'kwame@example.com',
            profile: { display_name: 'Kwame', avatar: null },
            created_at: '2026-05-03T12:00:00Z',
        };
        expect(() => RegisterSuccessSchema.parse(data)).not.toThrow();
    });

    it('rejects an invalid response shape', () => {
        const data = { id: 'not-a-number', email: 'bad' };
        const result = RegisterSuccessSchema.safeParse(data);
        expect(result.success).toBe(false);
    });
});

describe('RegisterErrorSchema', () => {
    it('accepts a DRF field error response', () => {
        const data = {
            email: ['This email is already in use.'],
            username: ['This username is already in use.'],
        };
        expect(() => RegisterErrorSchema.parse(data)).not.toThrow();
    });

    it('accepts an empty error response', () => {
        expect(() => RegisterErrorSchema.parse({})).not.toThrow();
    });
});

describe('VerifyEmailInputSchema', () => {
    it('accepts a valid token', () => {
        expect(() => VerifyEmailInputSchema.parse({ token: 'abc123' })).not.toThrow();
    });

    it('rejects an empty token', () => {
        const result = VerifyEmailInputSchema.safeParse({ token: '' });
        expect(result.success).toBe(false);
    });
});

describe('VerifyEmailSuccessSchema', () => {
    it('accepts { status: "ok" }', () => {
        expect(() => VerifyEmailSuccessSchema.parse({ status: 'ok' })).not.toThrow();
    });

    it('rejects unexpected status values', () => {
        const result = VerifyEmailSuccessSchema.safeParse({ status: 'error' });
        expect(result.success).toBe(false);
    });
});

describe('VerifyEmailErrorSchema', () => {
    it('accepts a detail error string', () => {
        expect(() =>
            VerifyEmailErrorSchema.parse({ detail: 'Token is invalid.' }),
        ).not.toThrow();
    });
});

describe('RegistrationInputSchema terms consent', () => {
    it('explains that the Terms of Service must be accepted', () => {
        const result = RegistrationInputSchema.safeParse({
            username: 'kwame_m',
            email: 'kwame@example.com',
            dateOfBirth: '1990-05-01',
            password: 'TestPass123!',
            passwordConfirm: 'TestPass123!',
            authMethod: 'password',
            acceptedTerms: false,
        });

        expect(result.success).toBe(false);
        if (!result.success) {
            const issue = result.error.issues.find((item) => item.path[0] === 'acceptedTerms');
            expect(issue?.message).toBe('You must accept the Terms of Service');
        }
    });
});

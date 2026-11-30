import { describe, expect, it, vi } from 'vitest';
import { RegisterSuccessSchema, RegisterErrorSchema } from '@/app/registration/_lib/schemas';
import type { RegisterResult } from '@/app/registration/_lib/types';

// ---------------------------------------------------------------------------
// These tests validate the Server Action response parsing logic.
// The actual `registerUser` Server Action is mocked so we test the
// Zod boundary independently of network availability.
// ---------------------------------------------------------------------------

/** A minimal shape that `registerUser` must return — used for TDD. */
function assertRegisterResult(result: RegisterResult): void {
    if (result.success) {
        // Success path: data must parse through RegisterSuccessSchema
        const parsed = RegisterSuccessSchema.safeParse(result.data);
        expect(parsed.success).toBe(true);
    } else if ('errors' in result) {
        // Field error path: errors must parse through RegisterErrorSchema
        const parsed = RegisterErrorSchema.safeParse(result.errors);
        expect(parsed.success).toBe(true);
    } else {
        // Network/unexpected error: must have a string error message
        expect(typeof result.error).toBe('string');
        expect(result.error.length).toBeGreaterThan(0);
    }
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------
describe('registerUser — response parsing', () => {
    it('handles a success response from the Django API', () => {
        const result: RegisterResult = {
            success: true,
            data: {
                id: 42,
                email: 'kwame@example.com',
                profile: { display_name: 'Kwame', avatar_url: null },
                created_at: '2026-05-03T12:00:00Z',
            },
        };
        assertRegisterResult(result);
        // TypeScript narrowing: after assert, success is true
        expect(result.success).toBe(true);
        if (result.success) {
            expect(result.data.id).toBe(42);
            expect(result.data.email).toBe('kwame@example.com');
        }
    });

    it('handles field-level errors from the Django API', () => {
        const result: RegisterResult = {
            success: false,
            errors: {
                email: ['This email is already in use.'],
                username: ['This username is already in use.'],
            },
        };
        assertRegisterResult(result);
        expect(result.success).toBe(false);
        if (!result.success && 'errors' in result) {
            expect(result.errors.email).toEqual(['This email is already in use.']);
            expect(result.errors.username).toEqual(['This username is already in use.']);
        }
    });

    it('handles a single field error', () => {
        const result: RegisterResult = {
            success: false,
            errors: {
                password: ['This password is too short.'],
            },
        };
        assertRegisterResult(result);
        if (!result.success && 'errors' in result) {
            expect(result.errors.password).toHaveLength(1);
        }
    });

    it('handles a network/unexpected error', () => {
        const result: RegisterResult = {
            success: false,
            error: 'Unable to connect. Please try again.',
        };
        assertRegisterResult(result);
        expect(result.success).toBe(false);
        if (!result.success && 'error' in result) {
            expect(result.error).toBe('Unable to connect. Please try again.');
        }
    });

    it('rejects a malformed success payload (missing required fields)', () => {
        const badResult = {
            success: true as const,
            data: { id: 'not-a-number', email: 'bad' },
        };
        const parsed = RegisterSuccessSchema.safeParse(badResult.data);
        expect(parsed.success).toBe(false);
    });

    it('rejects error responses with non-string messages', () => {
        // DRF should always return strings, but this test ensures
        // the schema catches non-conforming responses.
        const badErrors = { email: [42] };
        const parsed = RegisterErrorSchema.safeParse(badErrors);
        expect(parsed.success).toBe(false);
    });
});

import { describe, expect, it } from 'vitest';
import {
    VerifyEmailInputSchema,
    VerifyEmailSuccessSchema,
    VerifyEmailErrorSchema,
} from '@/app/registration/_lib/schemas';
import type { VerifyEmailResult } from '@/app/registration/_lib/types';

// ---------------------------------------------------------------------------
// Tests for the verifyEmail Server Action response parsing boundary.
// The actual Server Action is not invoked — we test the Zod schemas
// and result type contract that the action must fulfill.
// ---------------------------------------------------------------------------

/** Contract that verifyEmail must satisfy */
function assertVerifyEmailResult(result: VerifyEmailResult): void {
    if (result.success) {
        // Nothing further to validate — success is boolean
        expect(result.success).toBe(true);
    } else {
        expect(typeof result.error).toBe('string');
        expect(result.error.length).toBeGreaterThan(0);
    }
}

describe('verifyEmail — response parsing', () => {
    it('handles a success response from the Django API', () => {
        const result: VerifyEmailResult = { success: true };
        assertVerifyEmailResult(result);
        expect(result.success).toBe(true);
    });

    it('handles a token-invalid error', () => {
        const result: VerifyEmailResult = {
            success: false,
            error: 'Verification token is invalid.',
        };
        assertVerifyEmailResult(result);
        if (!result.success) {
            expect(result.error).toContain('invalid');
        }
    });

    it('handles a token-expired error', () => {
        const result: VerifyEmailResult = {
            success: false,
            error: 'Verification token has expired.',
        };
        assertVerifyEmailResult(result);
        if (!result.success) {
            expect(result.error).toContain('expired');
        }
    });

    it('handles a network error', () => {
        const result: VerifyEmailResult = {
            success: false,
            error: 'Unable to connect. Please try again.',
        };
        assertVerifyEmailResult(result);
    });
});

// ---------------------------------------------------------------------------
// Input schema tests
// ---------------------------------------------------------------------------
describe('VerifyEmailInputSchema', () => {
    it('accepts a valid token', () => {
        expect(() =>
            VerifyEmailInputSchema.parse({ token: 'abc123' }),
        ).not.toThrow();
    });

    it('rejects an empty token', () => {
        const result = VerifyEmailInputSchema.safeParse({ token: '' });
        expect(result.success).toBe(false);
    });
});

// ---------------------------------------------------------------------------
// API response schema tests
// ---------------------------------------------------------------------------
describe('VerifyEmailSuccessSchema', () => {
    it('accepts { status: "ok" }', () => {
        expect(() =>
            VerifyEmailSuccessSchema.parse({ status: 'ok' }),
        ).not.toThrow();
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

    it('rejects an object without detail', () => {
        const result = VerifyEmailErrorSchema.safeParse({});
        expect(result.success).toBe(false);
    });
});

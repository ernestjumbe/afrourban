import { describe, expect, it } from 'vitest';

import { getProblemCode, parseApiErrors } from '@/app/registration/_lib/parse-errors';

describe('parseApiErrors', () => {
    it('reads field errors from a Problem Details body', () => {
        const body = {
            type: 'about:blank',
            title: 'Bad Request',
            status: 400,
            detail: 'Validation failed',
            instance: '/api/v1/auth/register/',
            errors: { accept_terms: ['You must accept the Terms of Service.'], email: ['Taken.'] },
        };

        expect(parseApiErrors(body)).toEqual({
            acceptedTerms: ['You must accept the Terms of Service.'],
            email: ['Taken.'],
        });
    });

    it('maps terms_version errors onto the terms checkbox', () => {
        expect(parseApiErrors({ errors: { terms_version: ['This field is required.'] } })).toEqual({
            acceptedTerms: ['This field is required.'],
        });
    });

    it('still reads a flat DRF body', () => {
        expect(parseApiErrors({ password_confirm: ['Passwords do not match.'] })).toEqual({
            passwordConfirm: ['Passwords do not match.'],
        });
    });

    it('turns a Problem Details detail into a form error without metadata keys', () => {
        expect(parseApiErrors({ type: 'about:blank', title: 'Conflict', status: 409, detail: 'Changed.', code: 'x' })).toEqual({
            _form: ['Changed.'],
        });
    });
});

describe('getProblemCode', () => {
    it('returns the code when present', () => {
        expect(getProblemCode({ code: 'terms_version_outdated' })).toBe('terms_version_outdated');
        expect(getProblemCode({ detail: 'x' })).toBeNull();
        expect(getProblemCode(null)).toBeNull();
    });
});

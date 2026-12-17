import { describe, expect, it } from 'vitest';
import { z } from 'zod';

import {
    formDataToStrings,
    formError,
    formSuccess,
    initialFormState,
    zodFieldErrors,
} from '@/lib/forms/form-state';

describe('initialFormState', () => {
    it('is idle with no message or errors', () => {
        expect(initialFormState).toEqual({ status: 'idle' });
    });
});

describe('formSuccess / formError', () => {
    it('builds a success state', () => {
        expect(formSuccess('Saved.')).toEqual({ status: 'success', message: 'Saved.' });
    });

    it('builds an error state without field errors', () => {
        const state = formError('Something went wrong.');
        expect(state).toEqual({ status: 'error', message: 'Something went wrong.' });
        expect('fieldErrors' in state).toBe(false);
    });

    it('builds an error state with field errors', () => {
        expect(formError('Fix the errors.', { bio: ['Too long'] })).toEqual({
            status: 'error',
            message: 'Fix the errors.',
            fieldErrors: { bio: ['Too long'] },
        });
    });
});

describe('zodFieldErrors', () => {
    const schema = z.object({
        name: z.string().min(2, 'Name too short').max(3, 'Name too long'),
        bio: z.string().max(5, 'Bio too long'),
        website: z.string().optional(),
    });

    it('returns per-field messages and drops fields without errors', () => {
        const result = schema.safeParse({ name: 'a', bio: 'way too long' });
        expect(result.success).toBe(false);
        if (result.success) return;
        const errors = zodFieldErrors(result.error);
        expect(errors).toEqual({ name: ['Name too short'], bio: ['Bio too long'] });
        expect(Object.keys(errors)).not.toContain('website');
    });

    it('returns an empty object when only form-level errors exist', () => {
        const refined = z.object({ a: z.string() }).refine(() => false, { message: 'Form error' });
        const result = refined.safeParse({ a: 'x' });
        expect(result.success).toBe(false);
        if (result.success) return;
        expect(zodFieldErrors(result.error)).toEqual({});
    });
});

describe('formDataToStrings', () => {
    it('reads requested keys, defaulting missing and file values to empty strings', () => {
        const formData = new FormData();
        formData.set('name', '  Ada  ');
        formData.set('bio', '');
        formData.set('avatar', new File(['x'], 'a.png', { type: 'image/png' }));
        formData.set('ignored', 'nope');

        expect(formDataToStrings(formData, ['name', 'bio', 'avatar', 'missing'] as const)).toEqual({
            name: '  Ada  ',
            bio: '',
            avatar: '',
            missing: '',
        });
    });
});

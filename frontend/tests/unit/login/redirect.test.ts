import { describe, expect, it } from 'vitest';

import { getSafeRedirectPath } from '@/app/login/_lib/redirect';

describe('getSafeRedirectPath', () => {
    it('keeps same-site paths, including query and hash', () => {
        expect(getSafeRedirectPath('/settings/profile?tab=security#passkeys')).toBe('/settings/profile?tab=security#passkeys');
        expect(getSafeRedirectPath(['/saved', '/other'])).toBe('/saved');
    });

    it.each([
        undefined,
        '',
        'https://evil.example/phish',
        '//evil.example/phish',
        '/\\evil.example',
        'javascript:alert(1)',
        'saved',
        '/login',
        '/login?callbackUrl=/login',
    ])('falls back to the homepage for %j', (value) => {
        expect(getSafeRedirectPath(value)).toBe('/');
    });
});

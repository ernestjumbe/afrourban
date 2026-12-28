import { describe, expect, it } from 'vitest';

import { getVisibleNavigationItems, siteShell } from '@/lib/site-config';

describe('site-config', () => {
    it('lists the parts of the site in the main menu', () => {
        expect(getVisibleNavigationItems()).toEqual([
            { label: 'Quizzes', href: '/quizzes' },
            { label: 'Events', href: '/events' },
            { label: 'Brand Spaces', href: '/brand-spaces' },
        ]);
        expect(siteShell.wordmark).toBe('AfroUrban');
    });
});

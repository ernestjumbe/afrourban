import { describe, expect, it } from 'vitest';

import { getVisibleNavigationItems, siteShell } from '@/lib/site-config';

describe('site-config', () => {
    it('lists the four parts of the site in the main menu', () => {
        expect(getVisibleNavigationItems()).toEqual([
            { label: 'Stories', href: '/stories' },
            { label: 'Quizzes', href: '/quizzes' },
            { label: 'Events', href: '/events' },
            { label: 'Businesses', href: '/businesses' },
        ]);
        expect(siteShell.wordmark).toBe('AfroUrban');
    });
});

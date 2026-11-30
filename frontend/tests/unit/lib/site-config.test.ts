import { describe, expect, it } from 'vitest';

import {
    getVisibleNavigationItems,
    getReservedNavigationItems,
    siteShell,
} from '@/lib/site-config';

describe('site-config', () => {
    it('exposes the editorial category destinations through the visible navigation helper', () => {
        expect(getVisibleNavigationItems()).toEqual([
            { label: 'Businesses', href: '/businesses' },
            { label: 'Music', href: '/music' },
            { label: 'Fashion', href: '/fashion' },
            { label: 'Art', href: '/art' },
            { label: 'Stories', href: '/stories' },
            { label: 'Events', href: '/events' },
            { label: 'Podcasts', href: '/podcasts' },
        ]);
    });

    it('keeps reserved future destinations separate from launch navigation', () => {
        expect(getReservedNavigationItems()).toEqual([
            {
                href: '/stories',
                label: 'Stories',
            },
            {
                href: '/events',
                label: 'Events',
            },
            {
                href: '/organizations',
                label: 'Organizations',
            },
        ]);
        expect(siteShell.wordmark).toBe('AfroUrban');
    });
});

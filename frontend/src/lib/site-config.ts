import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';

export type SiteNavigationItem = {
    label: string;
    href: string;
};

export const siteShell = {
    wordmark: 'AfroUrban',
    tagline: 'African lives, wherever they are lived',
    description: EVENTS_AND_BRAND_SPACES_ENABLED
        ? 'Quizzes to play, events to go to and Brand Spaces to visit, from African lives wherever they are lived.'
        : 'Quizzes about African lives, wherever they are lived. Play on your own or live with others.',
};

const mainNavigation: SiteNavigationItem[] = [
    { label: 'Quizzes', href: '/quizzes' },
    ...(EVENTS_AND_BRAND_SPACES_ENABLED
        ? [
              { label: 'Events', href: '/events' },
              { label: 'Brand Spaces', href: '/brand-spaces' },
          ]
        : []),
];

/** Legal pages linked from the footer (content managed in the Wagtail CMS). */
export const legalNavigation: ReadonlyArray<{ slug: 'terms' | 'privacy' | 'cookies'; label: string; href: string }> = [
    { slug: 'terms', label: 'Terms of Service', href: '/legal/terms' },
    { slug: 'privacy', label: 'Privacy Policy', href: '/legal/privacy' },
    { slug: 'cookies', label: 'Cookie Policy', href: '/legal/cookies' },
];

/** AfroUrban's own profiles, linked from the footer. */
export const socialLinks: ReadonlyArray<SiteNavigationItem> = [
    { label: 'Instagram', href: 'https://www.instagram.com/afrourbandk' },
    { label: 'TikTok', href: 'https://www.tiktok.com/@afrourban' },
    { label: 'Facebook', href: 'https://www.facebook.com/afrourbandk' },
    { label: 'YouTube', href: 'https://www.youtube.com/@afrourban6151' },
    { label: 'X', href: 'https://x.com/afrourbanco' },
];

export const siteExtensionPoints = {
    authRoutePrefixes: ['/account', '/notifications', '/saved', '/settings'],
    bffRoutePrefix: '/api',
};

export function getVisibleNavigationItems(): SiteNavigationItem[] {
    return mainNavigation;
}

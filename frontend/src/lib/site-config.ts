export type SiteNavigationItem = {
    label: string;
    href: string;
};

export const siteShell = {
    wordmark: 'AfroUrban',
    tagline: 'African lives, wherever they are lived',
    description: 'Quizzes to play, events to go to and Brand Spaces to visit, from African lives wherever they are lived.',
};

const mainNavigation: SiteNavigationItem[] = [
    { label: 'Quizzes', href: '/quizzes' },
    { label: 'Events', href: '/events' },
    { label: 'Brand Spaces', href: '/brand-spaces' },
];

/** Legal pages linked from the footer (content managed in the Wagtail CMS). */
export const legalNavigation: ReadonlyArray<{ slug: 'terms' | 'privacy' | 'cookies'; label: string; href: string }> = [
    { slug: 'terms', label: 'Terms of Service', href: '/legal/terms' },
    { slug: 'privacy', label: 'Privacy Policy', href: '/legal/privacy' },
    { slug: 'cookies', label: 'Cookie Policy', href: '/legal/cookies' },
];

export const siteExtensionPoints = {
    authRoutePrefixes: ['/account', '/notifications', '/saved', '/settings'],
    bffRoutePrefix: '/api',
};

export function getVisibleNavigationItems(): SiteNavigationItem[] {
    return mainNavigation;
}

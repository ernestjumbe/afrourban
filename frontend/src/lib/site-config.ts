export type SiteNavigationItem = {
    label: string;
    href: string;
    isPrimary?: boolean;
};

export type ReservedNavigationItem = {
    label: string;
    href: string;
};

export type ThemeName = 'dark' | 'light';

export type ThemeTokens = {
    bg: string;
    text: string;
    textMuted: string;
    textSubtle: string;
    border: string;
    borderStrong: string;
    cardBg: string;
    chipBg: string;
    navBg: string;
    navBorder: string;
    input: string;
};

export const siteShell = {
    theme: 'dark' as ThemeName,
    goldTrimHeight: 6,
    contentWidth: '1400px',
    wordmark: 'AfroUrban',
    description: 'Stories, places, and people shaping the AfroUrban city rhythm.',
    newsletterHeading: 'Stay in the Loop',
    newsletterBody: 'Events, culture, and community — straight to your inbox.',
};

/** Legal pages linked from the footer (content managed in the Wagtail CMS). */
export const legalNavigation: ReadonlyArray<{ slug: 'terms' | 'privacy' | 'cookies'; label: string; href: string }> = [
    { slug: 'terms', label: 'Terms of Service', href: '/legal/terms' },
    { slug: 'privacy', label: 'Privacy Policy', href: '/legal/privacy' },
    { slug: 'cookies', label: 'Cookie Policy', href: '/legal/cookies' },
];

export const siteExtensionPoints = {
    authRoutePrefixes: ['/account', '/saved', '/settings'],
    bffRoutePrefix: '/api',
};

export function getThemeTokens(isDark: boolean): ThemeTokens {
    return isDark
        ? {
            bg: 'bg-[#0e0e0e]',
            text: 'text-white',
            textMuted: 'text-white/55',
            textSubtle: 'text-white/35',
            border: 'border-white/[0.08]',
            borderStrong: 'border-white/15',
            cardBg: 'bg-white/[0.03]',
            chipBg: 'bg-white/[0.04]',
            navBg: 'bg-[#0e0e0e]/95',
            navBorder: 'border-white/[0.06]',
            input: 'bg-white/[0.04] border-white/[0.08] text-white placeholder:text-white/30',
        }
        : {
            bg: 'bg-white',
            text: 'text-[#1A1A1A]',
            textMuted: 'text-[#1A1A1A]/60',
            textSubtle: 'text-[#1A1A1A]/40',
            border: 'border-[#1A1A1A]/[0.08]',
            borderStrong: 'border-[#1A1A1A]/15',
            cardBg: 'bg-[#1A1A1A]/[0.02]',
            chipBg: 'bg-[#1A1A1A]/[0.04]',
            navBg: 'bg-white/95',
            navBorder: 'border-[#1A1A1A]/[0.06]',
            input: 'bg-white border-[#1A1A1A]/15 text-[#1A1A1A] placeholder:text-[#1A1A1A]/35',
        };
}

const launchNavigation: SiteNavigationItem[] = [
    { label: 'Businesses', href: '/businesses' },
    { label: 'Music', href: '/music' },
    { label: 'Fashion', href: '/fashion' },
    { label: 'Art', href: '/art' },
    { label: 'Stories', href: '/stories' },
    { label: 'Events', href: '/events' },
    { label: 'Podcasts', href: '/podcasts' },
];

const reservedNavigation: ReservedNavigationItem[] = [
    {
        label: 'Stories',
        href: '/stories',
    },
    {
        label: 'Events',
        href: '/events',
    },
    {
        label: 'Organizations',
        href: '/organizations',
    },
];

export function getVisibleNavigationItems(): SiteNavigationItem[] {
    return launchNavigation;
}

export function getReservedNavigationItems(): ReservedNavigationItem[] {
    return reservedNavigation;
}
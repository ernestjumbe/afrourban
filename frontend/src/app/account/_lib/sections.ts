import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';

export type AccountSectionLink = {
    label: string;
    href: string;
    /** Staff accounts have no profile page, so these are not for them. */
    isForMembers?: boolean;
};

/** Sections of the signed-in account area, in navigation order. */
export const accountSections: readonly AccountSectionLink[] = [
    { label: 'Profile', href: '/account/profile' },
    { label: 'Followers', href: '/account/followers', isForMembers: true },
    { label: 'Privacy', href: '/account/privacy', isForMembers: true },
    { label: 'Saved quizzes', href: '/account/quizzes' },
    ...(EVENTS_AND_BRAND_SPACES_ENABLED
        ? [
              { label: 'Saved events', href: '/account/events' },
              { label: 'Hosting', href: '/account/hosting' },
              { label: 'Your Brand Spaces', href: '/account/brand-spaces' },
          ]
        : []),
    { label: 'Settings', href: '/account/settings' },
];

/** Whether `pathname` is inside the section that starts at `href`. */
export function isActiveSection(pathname: string, href: string): boolean {
    return pathname === href || pathname.startsWith(`${href}/`);
}

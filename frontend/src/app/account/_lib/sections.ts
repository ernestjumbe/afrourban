export type AccountSectionLink = { label: string; href: string };

/** Sections of the signed-in account area, in navigation order. */
export const accountSections: readonly AccountSectionLink[] = [
    { label: 'Profile', href: '/account/profile' },
    { label: 'Organizations', href: '/account/organizations' },
    { label: 'Settings', href: '/account/settings' },
];

/** Whether `pathname` is inside the section that starts at `href`. */
export function isActiveSection(pathname: string, href: string): boolean {
    return pathname === href || pathname.startsWith(`${href}/`);
}

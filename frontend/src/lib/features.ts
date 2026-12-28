/**
 * Whether events and Brand Spaces are open. They are off for the launch: only quizzes are.
 *
 * Off, their pages and share images answer 404 (`proxy.ts`, `app/og/`), and no menu, search
 * or text mentions them. Next.js puts the value into the code when it builds, so a change
 * needs a new build. Django has its own switch, `EVENTS_AND_BRAND_SPACES_ENABLED` in
 * `backend/config/settings/base.py`; change both together.
 */
export const EVENTS_AND_BRAND_SPACES_ENABLED = process.env.NEXT_PUBLIC_EVENTS_AND_BRAND_SPACES_ENABLED === 'true';

const LISTING_PATHS = ['/events', '/brand-spaces', '/account/events', '/account/hosting', '/account/brand-spaces'];

/** Whether the address belongs to a feature that is switched off. */
export function isClosedPath(pathname: string): boolean {
    return !EVENTS_AND_BRAND_SPACES_ENABLED && LISTING_PATHS.some((path) => pathname === path || pathname.startsWith(`${path}/`));
}

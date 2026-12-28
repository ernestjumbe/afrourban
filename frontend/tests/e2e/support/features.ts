/**
 * Whether the server under test has events and Brand Spaces switched on (`src/lib/features.ts`).
 * The managed server gets the same environment as the tests. With PLAYWRIGHT_BASE_URL, set the
 * variable to what that server and its Django were started with.
 */
export const listingsEnabled = process.env.NEXT_PUBLIC_EVENTS_AND_BRAND_SPACES_ENABLED === 'true';

export const listingsSkipReason = 'Events and Brand Spaces are switched off: set NEXT_PUBLIC_EVENTS_AND_BRAND_SPACES_ENABLED=true.';

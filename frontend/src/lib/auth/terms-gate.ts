/**
 * Paths a user who must re-accept the Terms of Service can still visit:
 * the legal pages themselves (including `/legal/accept`), sign-in,
 * registration and password reset, and the BFF/Auth.js API routes.
 */
const TERMS_GATE_EXEMPT_PREFIXES = ['/legal', '/login', '/registration', '/password-reset', '/api'];

export const TERMS_ACCEPT_PATH = '/legal/accept';

export function isTermsGateExemptPath(pathname: string): boolean {
    return TERMS_GATE_EXEMPT_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`));
}

/** Build the re-accept URL that returns the user to where they were going. */
export function buildTermsAcceptUrl(origin: string, pathname: string, search: string): URL {
    const url = new URL(TERMS_ACCEPT_PATH, origin);

    url.searchParams.set('callbackUrl', `${pathname}${search}`);

    return url;
}

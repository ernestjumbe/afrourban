export const DEFAULT_LOGIN_REDIRECT = '/';

/**
 * Accept only same-site relative paths as post-login destinations, so a crafted
 * `callbackUrl` cannot send a freshly authenticated user to another origin.
 */
export function getSafeRedirectPath(value: unknown): string {
    const candidate = Array.isArray(value) ? value[0] : value;

    if (typeof candidate !== 'string' || !candidate.startsWith('/') || candidate.startsWith('//') || candidate.includes('\\')) {
        return DEFAULT_LOGIN_REDIRECT;
    }

    try {
        const url = new URL(candidate, 'http://afrourban.local');

        if (url.origin !== 'http://afrourban.local' || url.pathname === '/login') {
            return DEFAULT_LOGIN_REDIRECT;
        }

        return `${url.pathname}${url.search}${url.hash}`;
    } catch {
        return DEFAULT_LOGIN_REDIRECT;
    }
}

import { getReservedServerConfig } from '@/lib/env';

/**
 * Django builds media URLs from the host of the server-to-server request, so
 * in Docker they point at an internal name (e.g. `http://backend:8000/media/…`)
 * the browser cannot reach. Server code passes those URLs through
 * `publicMediaUrl`, which turns media served by the Django origin into the
 * same-origin `/media/…` path proxied by `src/app/media/[...path]/route.ts`.
 * URLs on any other origin (for example object storage) are returned unchanged.
 */

/** Origin of the configured Django API, or null when it is not configured. */
export function apiOrigin(): string | null {
    try {
        const apiUrl = getReservedServerConfig().apiUrl;

        return apiUrl ? new URL(apiUrl).origin : null;
    } catch {
        return null;
    }
}

export function publicMediaUrl(url: string | null | undefined): string | null {
    if (!url) {
        return null;
    }

    const origin = apiOrigin();

    try {
        const parsed = new URL(url);

        if (origin && parsed.origin === origin && parsed.pathname.startsWith('/media/')) {
            return `${parsed.pathname}${parsed.search}`;
        }

        return url;
    } catch {
        // Relative URLs ("/media/…") already resolve against this site.
        return url;
    }
}

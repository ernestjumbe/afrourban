import { apiOrigin } from '@/lib/api/media';

const REQUEST_TIMEOUT_MS = 10_000;
const FORWARDED_HEADERS = ['content-type', 'content-length', 'cache-control', 'etag', 'last-modified'];

/**
 * Same-origin proxy for media files served by Django (`/media/**`), used for
 * images whose Django URL names an internal host. See `src/lib/api/media.ts`.
 * Only GET is supported and only the media prefix is reachable.
 */
export async function GET(_request: Request, { params }: { params: Promise<{ path: string[] }> }) {
    const { path } = await params;
    const origin = apiOrigin();

    if (!origin || path.length === 0 || path.some((segment) => segment === '' || segment === '.' || segment === '..')) {
        return new Response('Not found', { status: 404 });
    }

    const target = new URL(`/media/${path.map(encodeURIComponent).join('/')}`, origin);
    let upstream: Response;

    try {
        upstream = await fetch(target, { cache: 'no-store', signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
    } catch {
        return new Response('Media unavailable', { status: 502 });
    }

    if (!upstream.ok || !upstream.body) {
        return new Response('Not found', { status: upstream.status === 404 ? 404 : 502 });
    }

    const headers = new Headers({ 'x-content-type-options': 'nosniff' });

    for (const name of FORWARDED_HEADERS) {
        const value = upstream.headers.get(name);

        if (value) {
            headers.set(name, value);
        }
    }

    return new Response(upstream.body, { status: 200, headers });
}

import { getReservedServerConfig } from '@/lib/env';

/*
 * Readiness: the frontend can serve real pages only if Django is ready. Asks the
 * backend's /health/ready/ (database + cache) server-side and reduces the answer
 * to ok / unavailable. Django's body is never forwarded. The deploy smoke test
 * calls this; container healthchecks use /api/live instead.
 */
export const dynamic = 'force-dynamic';

const READINESS_TIMEOUT_MS = 3000;

function respond(ready: boolean): Response {
    return Response.json(
        { status: ready ? 'ok' : 'unavailable' },
        { status: ready ? 200 : 503, headers: { 'Cache-Control': 'no-store' } },
    );
}

export async function GET(): Promise<Response> {
    try {
        const { apiUrl } = getReservedServerConfig();

        if (!apiUrl) {
            return respond(false);
        }

        const response = await fetch(`${apiUrl}/health/ready/`, {
            cache: 'no-store',
            signal: AbortSignal.timeout(READINESS_TIMEOUT_MS),
        });

        return respond(response.status === 200);
    } catch {
        // Invalid config, network error or timeout: all mean "not ready".
        return respond(false);
    }
}

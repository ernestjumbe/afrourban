/*
 * Liveness: proves the Next.js server is answering. Container healthchecks call
 * this. It must not read runtime config or call Django, so a backend outage never
 * gets a healthy frontend container restarted. Dependency state is /api/health.
 */
export const dynamic = 'force-dynamic';

export function GET(): Response {
    return Response.json({ status: 'ok' }, { status: 200, headers: { 'Cache-Control': 'no-store' } });
}

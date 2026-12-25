import type { NextRequest } from 'next/server';

import { handlers, isAuthConfigured } from '@/auth';
import { withoutUnchangedSessionCookie } from '@/lib/auth/session-writes';

/*
 * Without AUTH_SECRET the public site still runs: session lookups report
 * "signed out" instead of failing, and everything else is unavailable.
 */
function unconfiguredResponse(request: NextRequest): Response {
    if (request.method === 'GET' && request.nextUrl.pathname.endsWith('/session')) {
        return Response.json(null);
    }

    return Response.json({ message: 'Authentication is not configured.' }, { status: 503 });
}

export async function GET(request: NextRequest) {
    return isAuthConfigured()
        ? withoutUnchangedSessionCookie(() => handlers.GET(request))
        : unconfiguredResponse(request);
}

export function POST(request: NextRequest) {
    return isAuthConfigured() ? handlers.POST(request) : unconfiguredResponse(request);
}

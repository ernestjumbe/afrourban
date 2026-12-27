import { z } from 'zod';

import { peekDjangoAccessToken } from '@/lib/auth/session-token';
import { getReservedServerConfig } from '@/lib/env';

const NO_STORE = { 'Cache-Control': 'no-store' };
const REQUEST_TIMEOUT_MS = 5_000;

const CountSchema = z.object({ count: z.number().int().nonnegative() });

/** The number of unread notifications, or null when it is not known now. */
async function unreadCount(): Promise<number | null> {
    try {
        const token = await peekDjangoAccessToken();
        const { apiUrl } = getReservedServerConfig();

        if (!token || !apiUrl) {
            return null;
        }

        // Not `djangoGet`: that may refresh the login or go to the login page.
        const response = await fetch(`${apiUrl}/notifications/unread-count/`, {
            headers: { Accept: 'application/json', Authorization: `Bearer ${token}` },
            cache: 'no-store',
            signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
        });

        return response.ok ? CountSchema.parse(await response.json()).count : null;
    } catch {
        return null;
    }
}

/**
 * `GET /api/notifications/count`: asked for by the bell about once a minute. It
 * must never refresh the login, so the proxy skips it, and `204` means "keep the
 * number you have".
 */
export async function GET(): Promise<Response> {
    const count = await unreadCount();

    return count === null ? new Response(null, { status: 204, headers: NO_STORE }) : Response.json({ count }, { headers: NO_STORE });
}

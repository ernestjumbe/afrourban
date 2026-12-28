import { peekDjangoAccessToken } from '@/lib/auth/session-token';
import { getReservedServerConfig } from '@/lib/env';
import { UploadIdSchema } from '@/lib/images/schemas';

const REQUEST_TIMEOUT_MS = 30_000;

/**
 * `POST /api/uploads/images/{id}`: stands in for the storage in local
 * development, where there is no bucket. In production the browser sends the
 * file to the storage itself, and this answers 404.
 *
 * The proxy skips this route (see `src/proxy.ts`), so the session is checked
 * here. It only reads the token: the action that started the upload has just
 * been through the proxy, which refreshes it.
 */
export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }): Promise<Response> {
    const { id } = await params;

    if (process.env.NODE_ENV === 'production' || !UploadIdSchema.safeParse(id).success) {
        return new Response(null, { status: 404 });
    }

    const token = await peekDjangoAccessToken();

    if (!token) {
        return new Response(null, { status: 401 });
    }

    try {
        const file = (await request.formData()).get('file');

        if (!(file instanceof File)) {
            return new Response(null, { status: 400 });
        }

        const body = new FormData();
        body.append('file', file);

        const response = await fetch(`${getReservedServerConfig().apiUrl}/images/uploads/${id}/file/`, {
            method: 'POST',
            headers: { Accept: 'application/json', Authorization: `Bearer ${token}` },
            body,
            cache: 'no-store',
            signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
        });

        return new Response(null, { status: response.status });
    } catch {
        return new Response(null, { status: 502 });
    }
}

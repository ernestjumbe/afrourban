import { redirect } from 'next/navigation';
import { z } from 'zod';

import { currentPathname, getAccessToken } from '@/lib/api/access-token';
import { getReservedServerConfig } from '@/lib/env';

/**
 * Server-only client for Django API calls (BFF). Never import
 * this from a client component: it reads the access token from the session.
 *
 * Paths are relative to `API_URL`, which already ends in `/api/v1`, so callers
 * pass e.g. `/profiles/me/` (the same convention as `src/lib/auth/django.ts`).
 */

const REQUEST_TIMEOUT_MS = 10_000;

const UNAVAILABLE_MESSAGE = 'The service is unavailable. Please try again.';
const INVALID_RESPONSE_MESSAGE = 'Unexpected response from the server.';
const VALIDATION_MESSAGE = 'Please check the highlighted fields.';
const RATE_LIMIT_MESSAGE = 'Too many requests. Please try again later.';
const GENERIC_MESSAGE = 'Something went wrong. Please try again.';

/** Django's generic problem detail for field validation errors; too vague to show. */
const GENERIC_VALIDATION_DETAIL = 'Validation failed';

export type ApiFailure = {
    ok: false;
    status: number;
    /** Field name → messages. Nested serializer errors use dotted keys (`address.city`). */
    fieldErrors: Record<string, string[]>;
    /** A message safe to show the user. */
    message: string;
    /** Machine-readable code from an RFC 9457 problem response, when present. */
    code?: string;
};

export type ApiResult<T> = { ok: true; status: number; data: T } | ApiFailure;

function failure(status: number, message: string, fieldErrors: Record<string, string[]> = {}, code?: string): ApiFailure {
    return code ? { ok: false, status, fieldErrors, message, code } : { ok: false, status, fieldErrors, message };
}

async function readJson(response: Response): Promise<unknown> {
    try {
        return await response.json();
    } catch {
        return null;
    }
}

function isRecord(value: unknown): value is Record<string, unknown> {
    return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** Flatten a DRF error value (string, string list or nested dict) into `fieldErrors`. */
function collectFieldErrors(value: unknown, key: string, into: Record<string, string[]>): void {
    if (typeof value === 'string') {
        into[key] = [...(into[key] ?? []), value];
    } else if (Array.isArray(value)) {
        value.forEach((item) => collectFieldErrors(item, key, into));
    } else if (isRecord(value)) {
        for (const [child, nested] of Object.entries(value)) {
            collectFieldErrors(nested, key ? `${key}.${child}` : child, into);
        }
    }
}

/**
 * Normalise a Django error body. Django sends RFC 9457 problems
 * (`{type, title, status, detail, instance, code?, errors?}`, see
 * `backend/config/exceptions.py`), where `errors` holds the DRF validation
 * dict (or list); views outside that handler may send a plain DRF dict.
 */
function parseErrorBody(body: unknown): { fieldErrors: Record<string, string[]>; detail?: string; code?: string } {
    const fieldErrors: Record<string, string[]> = {};

    if (!isRecord(body)) {
        return { fieldErrors };
    }

    const isProblem = 'status' in body && 'title' in body;
    const code = typeof body.code === 'string' ? body.code : undefined;

    if (isProblem) {
        if (Array.isArray(body.errors)) {
            collectFieldErrors(body.errors, 'non_field_errors', fieldErrors);
        } else {
            collectFieldErrors(body.errors, '', fieldErrors);
        }
    } else {
        const { detail: _detail, code: _code, ...fields } = body;
        collectFieldErrors(fields, '', fieldErrors);
    }

    const detail = typeof body.detail === 'string' && body.detail !== GENERIC_VALIDATION_DETAIL ? body.detail : undefined;

    return { fieldErrors, detail, code };
}

async function toResult<T>(response: Response, schema?: z.ZodType<T>): Promise<ApiResult<T>> {
    if (response.ok) {
        if (!schema || response.status === 204) {
            return { ok: true, status: response.status, data: null as T };
        }

        const parsed = schema.safeParse(await readJson(response));

        return parsed.success ? { ok: true, status: response.status, data: parsed.data } : failure(502, INVALID_RESPONSE_MESSAGE);
    }

    if (response.status === 401) {
        redirect(`/login?callbackUrl=${encodeURIComponent(await currentPathname())}`);
    }

    if (response.status >= 500) {
        return failure(503, UNAVAILABLE_MESSAGE);
    }

    const { fieldErrors, detail, code } = parseErrorBody(await readJson(response));

    if (response.status === 404) {
        return failure(404, 'Not found.', fieldErrors, code);
    }

    if (response.status === 429) {
        return failure(429, RATE_LIMIT_MESSAGE, fieldErrors, code);
    }

    const hasFieldErrors = Object.keys(fieldErrors).length > 0;
    const message =
        fieldErrors.non_field_errors?.[0] ?? detail ?? (hasFieldErrors ? VALIDATION_MESSAGE : GENERIC_MESSAGE);

    return failure(response.status, message, fieldErrors, code);
}

async function request<T>(
    method: 'GET' | 'POST' | 'PATCH' | 'DELETE',
    path: string,
    body: Record<string, unknown> | FormData | null,
    schema?: z.ZodType<T>,
    isPublic = false,
): Promise<ApiResult<T>> {
    let apiUrl: string | undefined;

    try {
        apiUrl = getReservedServerConfig().apiUrl;
    } catch {
        // Invalid runtime configuration is logged by env.ts; report it as unavailable.
        apiUrl = undefined;
    }

    if (!apiUrl) {
        return failure(503, UNAVAILABLE_MESSAGE);
    }

    const headers: Record<string, string> = { Accept: 'application/json' };

    if (!isPublic) {
        headers.Authorization = `Bearer ${await getAccessToken()}`;
    }

    let payload: BodyInit | undefined;

    if (body instanceof FormData) {
        // fetch sets the multipart Content-Type with its boundary.
        payload = body;
    } else if (body !== null) {
        headers['Content-Type'] = 'application/json';
        payload = JSON.stringify(body);
    }

    let response: Response;

    try {
        response = await fetch(`${apiUrl}${path}`, {
            method,
            headers,
            body: payload,
            cache: 'no-store',
            signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
        });
    } catch {
        return failure(503, UNAVAILABLE_MESSAGE);
    }

    return toResult(response, schema);
}

/**
 * GET `path` (relative to `API_URL`, e.g. `/profiles/me/`) as the signed-in user
 * and validate the JSON body with `schema`. Redirects to /login on a missing
 * session or a 401; every other failure is returned, never thrown.
 */
export function djangoGet<T>(path: string, schema: z.ZodType<T>): Promise<ApiResult<T>> {
    return request('GET', path, null, schema);
}

/**
 * Send a write as the signed-in user. `body` is JSON-encoded when it is an
 * object, sent as multipart when it is `FormData`, and omitted when `null`.
 * Without a `schema` (or on 204) the result's `data` is `null`. Redirects to
 * /login on a missing session or a 401; every other failure is returned.
 */
export function djangoSend<T = null>(
    method: 'POST' | 'PATCH' | 'DELETE',
    path: string,
    body: Record<string, unknown> | FormData | null,
    schema?: z.ZodType<T>,
): Promise<ApiResult<T>> {
    return request(method, path, body, schema);
}

/** GET a public endpoint. Sends no session, so it also works for signed-out visitors. */
export function djangoPublicGet<T>(path: string, schema: z.ZodType<T>): Promise<ApiResult<T>> {
    return request('GET', path, null, schema, true);
}

/** POST to a public endpoint without a session. */
export function djangoPublicPost<T>(path: string, body: Record<string, unknown>, schema: z.ZodType<T>): Promise<ApiResult<T>> {
    return request('POST', path, body, schema, true);
}

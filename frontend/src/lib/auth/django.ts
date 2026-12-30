import { z } from 'zod';

import { ADULT_AGE, ANALYTICS_CONSENT_AGE } from '@/lib/date-of-birth';
import { getReservedServerConfig } from '@/lib/env';

/**
 * Server-only client for the Django authentication endpoints.
 * Never import this from a client component.
 */

const REQUEST_TIMEOUT_MS = 10_000;

export type DjangoTokens = {
    accessToken: string;
    refreshToken: string;
    /** Access token expiry as a Unix timestamp in milliseconds. */
    accessTokenExpires: number;
    userId: string;
    email: string;
    /** Empty for tokens issued before Django added the `username` claim. */
    username: string;
    isStaff: boolean;
    /** True when the user must accept a newer Terms of Service version. */
    termsNeedsAcceptance: boolean;
    /** False for members under 18, and for those without a date of birth. */
    isAdult: boolean;
    /** False for members under 15, and for those without a date of birth. */
    mayChooseAnalytics: boolean;
};

export type DjangoAuthFailureCode =
    | 'invalid_credentials'
    | 'email_not_verified'
    | 'credential_not_found'
    | 'credential_disabled'
    | 'challenge_invalid'
    | 'passkey_failed'
    | 'rate_limited'
    | 'unavailable'
    | 'configuration';

export type DjangoAuthResult<T> = { ok: true; data: T } | { ok: false; code: DjangoAuthFailureCode };

export type PasskeyLoginOptions = {
    challengeId: string;
    options: Record<string, unknown>;
};

const tokenPairSchema = z.object({
    access: z.string().min(1),
    refresh: z.string().min(1),
});

const refreshResponseSchema = z.object({
    access: z.string().min(1),
    refresh: z.string().min(1).optional(),
});

const accessClaimsSchema = z.object({
    exp: z.number(),
    user_id: z.union([z.string(), z.number()]).transform(String),
    email: z.string().email(),
    username: z.string().optional().default(''),
    is_staff: z.boolean().optional().default(false),
    terms_needs_acceptance: z.boolean().optional().default(false),
    // Missing without a date of birth. Something unexpected here must not stop a login.
    age_verification: z.object({ age: z.number() }).optional().catch(undefined),
});

const passkeyOptionsSchema = z.object({
    challenge_id: z.string().min(1),
    options: z.object({ challenge: z.string().min(1) }).passthrough(),
});

const problemSchema = z.object({ code: z.string().optional() }).passthrough();

/** Codes Django sends in RFC 9457 problem responses, mapped to login failures. */
const PROBLEM_CODE_MAP: Record<string, DjangoAuthFailureCode> = {
    no_active_account: 'invalid_credentials',
    email_not_verified: 'email_not_verified',
    credential_not_found: 'credential_not_found',
    credential_disabled: 'credential_disabled',
    credential_cloned: 'credential_disabled',
    challenge_invalid: 'challenge_invalid',
};

/**
 * Read the claims Django embeds in its access tokens. The token comes straight
 * from Django over a server-to-server call, so the signature is not re-verified.
 */
export function decodeAccessClaims(accessToken: string): z.infer<typeof accessClaimsSchema> | null {
    const payload = accessToken.split('.')[1];

    if (!payload) {
        return null;
    }

    try {
        const parsed = accessClaimsSchema.safeParse(JSON.parse(Buffer.from(payload, 'base64url').toString('utf8')));

        return parsed.success ? parsed.data : null;
    } catch {
        return null;
    }
}

function toTokens(accessToken: string, refreshToken: string): DjangoTokens | null {
    const claims = decodeAccessClaims(accessToken);

    if (!claims) {
        return null;
    }

    return {
        accessToken,
        refreshToken,
        accessTokenExpires: claims.exp * 1000,
        userId: claims.user_id,
        email: claims.email,
        username: claims.username,
        isStaff: claims.is_staff,
        termsNeedsAcceptance: claims.terms_needs_acceptance,
        isAdult: (claims.age_verification?.age ?? 0) >= ADULT_AGE,
        mayChooseAnalytics: (claims.age_verification?.age ?? 0) >= ANALYTICS_CONSENT_AGE,
    };
}

async function requestJson(
    method: 'GET' | 'POST' | 'DELETE',
    path: string,
    body?: unknown,
    accessToken?: string,
): Promise<Response | 'unavailable' | 'configuration'> {
    const apiUrl = getReservedServerConfig().apiUrl;

    if (!apiUrl) {
        return 'configuration';
    }

    try {
        return await fetch(`${apiUrl}${path}`, {
            method,
            headers: {
                ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
                ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
            },
            ...(body === undefined ? {} : { body: JSON.stringify(body) }),
            cache: 'no-store',
            signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
        });
    } catch {
        return 'unavailable';
    }
}

async function postJson(path: string, body: unknown, accessToken?: string): Promise<Response | DjangoAuthFailureCode> {
    return requestJson('POST', path, body, accessToken);
}

async function readJson(response: Response): Promise<unknown> {
    try {
        return await response.json();
    } catch {
        return null;
    }
}

async function failureCode(response: Response, fallback: DjangoAuthFailureCode): Promise<DjangoAuthFailureCode> {
    if (response.status === 429) {
        return 'rate_limited';
    }

    if (response.status >= 500) {
        return 'unavailable';
    }

    const problem = problemSchema.safeParse(await readJson(response));
    const code = problem.success ? problem.data.code : undefined;

    return (code && PROBLEM_CODE_MAP[code]) || fallback;
}

async function tokensFromResponse(
    response: Response | DjangoAuthFailureCode,
    fallback: DjangoAuthFailureCode,
): Promise<DjangoAuthResult<DjangoTokens>> {
    if (typeof response === 'string') {
        return { ok: false, code: response };
    }

    if (!response.ok) {
        return { ok: false, code: await failureCode(response, fallback) };
    }

    const pair = tokenPairSchema.safeParse(await readJson(response));
    const tokens = pair.success ? toTokens(pair.data.access, pair.data.refresh) : null;

    return tokens ? { ok: true, data: tokens } : { ok: false, code: 'unavailable' };
}

export async function loginWithPassword(email: string, password: string): Promise<DjangoAuthResult<DjangoTokens>> {
    return tokensFromResponse(await postJson('/auth/token/', { email, password }), 'invalid_credentials');
}

export async function fetchPasskeyLoginOptions(): Promise<DjangoAuthResult<PasskeyLoginOptions>> {
    const response = await postJson('/auth/passkey/authenticate/options/', {});

    if (typeof response === 'string') {
        return { ok: false, code: response };
    }

    if (!response.ok) {
        return { ok: false, code: await failureCode(response, 'unavailable') };
    }

    const parsed = passkeyOptionsSchema.safeParse(await readJson(response));

    return parsed.success
        ? { ok: true, data: { challengeId: parsed.data.challenge_id, options: parsed.data.options } }
        : { ok: false, code: 'unavailable' };
}

export async function loginWithPasskey(challengeId: string, credential: unknown): Promise<DjangoAuthResult<DjangoTokens>> {
    return tokensFromResponse(
        await postJson('/auth/passkey/authenticate/complete/', { challenge_id: challengeId, credential }),
        'passkey_failed',
    );
}

export type RefreshResult =
    | { status: 'refreshed'; tokens: DjangoTokens }
    /** Django rejected the refresh token; the session must end. */
    | { status: 'invalid' }
    /** Django could not be reached; the caller may retry later. */
    | { status: 'unavailable' };

const REFRESH_CACHE_TTL_MS = 60_000;

type RefreshCache = Map<string, { result: Promise<RefreshResult>; expiresAt: number }>;

/*
 * Django rotates and blacklists refresh tokens, so each one can be used once.
 * The proxy, server components and route handlers can all see the same expired
 * session during one page load; sharing the in-flight result (across bundles,
 * hence globalThis) keeps them from spending the same refresh token twice.
 */
const refreshCache: RefreshCache = ((globalThis as { __afrourbanRefreshCache?: RefreshCache }).__afrourbanRefreshCache ??=
    new Map());

async function requestRefresh(refreshToken: string): Promise<RefreshResult> {
    const response = await postJson('/auth/token/refresh/', { refresh: refreshToken });

    if (typeof response === 'string') {
        return { status: 'unavailable' };
    }

    if (!response.ok) {
        return { status: response.status >= 500 || response.status === 429 ? 'unavailable' : 'invalid' };
    }

    const parsed = refreshResponseSchema.safeParse(await readJson(response));
    const tokens = parsed.success ? toTokens(parsed.data.access, parsed.data.refresh ?? refreshToken) : null;

    return tokens ? { status: 'refreshed', tokens } : { status: 'unavailable' };
}

export function refreshTokens(refreshToken: string): Promise<RefreshResult> {
    const now = Date.now();

    for (const [key, entry] of refreshCache) {
        if (entry.expiresAt <= now) {
            refreshCache.delete(key);
        }
    }

    const cached = refreshCache.get(refreshToken);

    if (cached) {
        return cached.result;
    }

    const result = requestRefresh(refreshToken).then((outcome) => {
        if (outcome.status === 'unavailable') {
            refreshCache.delete(refreshToken);
        }

        return outcome;
    });

    refreshCache.set(refreshToken, { result, expiresAt: now + REFRESH_CACHE_TTL_MS });

    return result;
}

/** Blacklist the refresh token in Django. Failures are ignored: the local session ends regardless. */
export async function logout(accessToken: string, refreshToken: string): Promise<void> {
    let response = await postJson('/auth/logout/', { refresh: refreshToken }, accessToken);

    if (typeof response !== 'string' && response.status === 401) {
        const refreshed = await refreshTokens(refreshToken);

        if (refreshed.status === 'refreshed') {
            response = await postJson('/auth/logout/', { refresh: refreshed.tokens.refreshToken }, refreshed.tokens.accessToken);
        }
    }
}

// ---------------------------------------------------------------------------
// Account and organization deletion
// ---------------------------------------------------------------------------

/** A Django RFC 9457 problem body, reduced to the parts the UI maps onto forms. */
export type DjangoProblem = {
    code?: string;
    detail?: string;
    errors?: Record<string, unknown>;
};

export type DjangoApiFailure =
    /** The access token was rejected (expired session or deactivated account). */
    | { ok: false; code: 'unauthorized' }
    /** Django refused the request; `problem` carries its field errors or code. */
    | { ok: false; code: 'rejected'; status: number; problem: DjangoProblem }
    | { ok: false; code: 'unavailable' | 'configuration' | 'rate_limited' };

export type DjangoApiResult<T> = { ok: true; data: T } | DjangoApiFailure;

const problemBodySchema = z
    .object({
        code: z.string().optional(),
        detail: z.string().optional(),
        errors: z.record(z.unknown()).optional(),
    })
    .passthrough();

const organizationBlockerSchema = z.object({
    id: z.number().int(),
    name: z.string(),
    event_count: z.number().int(),
    upcoming_event_count: z.number().int(),
});

export const accountDeletionStatusSchema = z.object({
    can_delete: z.boolean(),
    blockers: z.array(
        z.object({
            code: z.string(),
            organizations: z.array(organizationBlockerSchema).optional(),
        }),
    ),
    grace_days: z.number().int(),
    status: z.string().nullable(),
    scheduled_purge_at: z.string().nullable(),
});

export type AccountDeletionStatus = z.infer<typeof accountDeletionStatusSchema>;

const accountDeletionScheduledSchema = z.object({
    status: z.string(),
    scheduled_purge_at: z.string(),
});

async function apiResult<T>(
    response: Response | 'unavailable' | 'configuration',
    parse: (body: unknown) => T | null,
): Promise<DjangoApiResult<T>> {
    if (typeof response === 'string') {
        return { ok: false, code: response };
    }

    if (response.status === 401) {
        return { ok: false, code: 'unauthorized' };
    }

    if (response.status === 429) {
        return { ok: false, code: 'rate_limited' };
    }

    if (response.status >= 500) {
        return { ok: false, code: 'unavailable' };
    }

    if (!response.ok) {
        const problem = problemBodySchema.safeParse(await readJson(response));

        return { ok: false, code: 'rejected', status: response.status, problem: problem.success ? problem.data : {} };
    }

    const data = parse(response.status === 204 ? null : await readJson(response));

    return data === null ? { ok: false, code: 'unavailable' } : { ok: true, data };
}

function parseWith<T>(schema: z.ZodType<T>): (body: unknown) => T | null {
    return (body) => {
        const parsed = schema.safeParse(body);

        return parsed.success ? parsed.data : null;
    };
}

/** Whether the signed-in user can delete their account, and what blocks it. */
export async function fetchAccountDeletionStatus(accessToken: string): Promise<DjangoApiResult<AccountDeletionStatus>> {
    return apiResult(
        await requestJson('GET', '/auth/account/deletion/', undefined, accessToken),
        parseWith(accountDeletionStatusSchema),
    );
}

/** Schedule deletion of the signed-in account. Django deactivates it at once. */
export async function requestAccountDeletion(
    accessToken: string,
    input: { password: string; confirm: string },
): Promise<DjangoApiResult<{ scheduledPurgeAt: string }>> {
    return apiResult(await requestJson('POST', '/auth/account/deletion/', input, accessToken), (body) => {
        const parsed = accountDeletionScheduledSchema.safeParse(body);

        return parsed.success ? { scheduledPurgeAt: parsed.data.scheduled_purge_at } : null;
    });
}

/** Cancel a scheduled deletion with the emailed one-time token. Public: no session. */
export async function cancelAccountDeletion(token: string): Promise<DjangoApiResult<true>> {
    return apiResult(await requestJson('POST', '/auth/account/deletion/cancel/', { token }), () => true);
}

/** Ask Django to email a password reset link. The answer is the same whether or not the account exists. */
export async function requestPasswordReset(email: string): Promise<DjangoApiResult<true>> {
    return apiResult(await requestJson('POST', '/auth/password/reset/', { email }), () => true);
}

/** Set a new password with the emailed one-time token. Public: no session. */
export async function confirmPasswordReset(input: {
    token: string;
    password: string;
    passwordConfirm: string;
}): Promise<DjangoApiResult<true>> {
    return apiResult(
        await requestJson('POST', '/auth/password/reset/confirm/', {
            token: input.token,
            password: input.password,
            password_confirm: input.passwordConfirm,
        }),
        () => true,
    );
}

/** Permanently delete an organization the signed-in user owns. */
export async function deleteOrganization(
    accessToken: string,
    input: { organizationId: number; confirmName: string },
): Promise<DjangoApiResult<true>> {
    return apiResult(
        await requestJson('DELETE', `/organizations/${input.organizationId}/`, { confirm_name: input.confirmName }, accessToken),
        () => true,
    );
}

// ---------------------------------------------------------------------------
// Terms of Service
// ---------------------------------------------------------------------------

/** Django's 409 code when the accepted version is no longer the current one. */
export const TERMS_VERSION_OUTDATED = 'terms_version_outdated';

/**
 * Record that the signed-in user accepts a Terms of Service version
 * (`POST /legal/terms/accept/`). A stale version comes back as `rejected` with
 * status 409 and `problem.code === TERMS_VERSION_OUTDATED`.
 */
export async function acceptTerms(accessToken: string, version: string): Promise<DjangoApiResult<true>> {
    return apiResult(await requestJson('POST', '/legal/terms/accept/', { version }, accessToken), () => true);
}

export function resetRefreshCacheForTests(): void {
    refreshCache.clear();
}

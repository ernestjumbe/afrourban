import { z } from 'zod';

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
    isStaff: boolean;
    /** True when the user must accept a newer Terms of Service version. */
    termsNeedsAcceptance: boolean;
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
    is_staff: z.boolean().optional().default(false),
    terms_needs_acceptance: z.boolean().optional().default(false),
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
        isStaff: claims.is_staff,
        termsNeedsAcceptance: claims.terms_needs_acceptance,
    };
}

async function postJson(path: string, body: unknown, accessToken?: string): Promise<Response | DjangoAuthFailureCode> {
    const apiUrl = getReservedServerConfig().apiUrl;

    if (!apiUrl) {
        return 'configuration';
    }

    try {
        return await fetch(`${apiUrl}${path}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
            },
            body: JSON.stringify(body),
            cache: 'no-store',
            signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
        });
    } catch {
        return 'unavailable';
    }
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

export type AcceptTermsFailureCode = 'terms_version_outdated' | 'unauthorized' | 'unavailable' | 'configuration' | 'rejected';

/**
 * Record acceptance of a Terms of Service version (`POST /legal/terms/accept/`).
 * Retries once with refreshed tokens when the access token has expired.
 */
export async function acceptTerms(
    version: string,
    tokens: { accessToken: string; refreshToken: string },
): Promise<DjangoAuthResult<null> | { ok: false; code: AcceptTermsFailureCode }> {
    let response = await postJson('/legal/terms/accept/', { version }, tokens.accessToken);

    if (typeof response !== 'string' && response.status === 401) {
        const refreshed = await refreshTokens(tokens.refreshToken);

        if (refreshed.status === 'refreshed') {
            response = await postJson('/legal/terms/accept/', { version }, refreshed.tokens.accessToken);
        }
    }

    if (response === 'configuration') {
        return { ok: false, code: 'configuration' };
    }

    if (typeof response === 'string') {
        return { ok: false, code: 'unavailable' };
    }

    if (response.status === 201) {
        return { ok: true, data: null };
    }

    if (response.status === 409) {
        return { ok: false, code: 'terms_version_outdated' };
    }

    if (response.status === 401) {
        return { ok: false, code: 'unauthorized' };
    }

    return { ok: false, code: response.status >= 500 ? 'unavailable' : 'rejected' };
}

export function resetRefreshCacheForTests(): void {
    refreshCache.clear();
}

import NextAuth, { CredentialsSignin } from 'next-auth';
import type { User } from 'next-auth';
import type { JWT } from 'next-auth/jwt';
import Credentials from 'next-auth/providers/credentials';
import { z } from 'zod';

import {
    loginWithPasskey,
    loginWithPassword,
    logout,
    refreshTokens,
    type DjangoAuthFailureCode,
    type DjangoAuthResult,
    type DjangoTokens,
} from '@/lib/auth/django';
import { markSessionChanged } from '@/lib/auth/session-writes';

/** Refresh slightly before expiry so a token never lapses mid-request. */
const REFRESH_LEEWAY_MS = 30_000;

/** Matches Django's refresh token lifetime (SIMPLE_JWT.REFRESH_TOKEN_LIFETIME). */
const SESSION_MAX_AGE_SECONDS = 24 * 60 * 60;

export class DjangoSignInError extends CredentialsSignin {
    constructor(code: DjangoAuthFailureCode) {
        super();
        this.code = code;
    }
}

const passwordCredentialsSchema = z.object({
    email: z.string().email(),
    password: z.string().min(1),
});

const passkeyCredentialsSchema = z.object({
    challengeId: z.string().min(1),
    credential: z.string().min(1),
});

function toUser(result: DjangoAuthResult<DjangoTokens>): User {
    if (!result.ok) {
        throw new DjangoSignInError(result.code);
    }

    const { userId, email, username, isStaff, accessToken, refreshToken, accessTokenExpires, termsNeedsAcceptance } =
        result.data;

    return { id: userId, email, username, isStaff, accessToken, refreshToken, accessTokenExpires, termsNeedsAcceptance };
}

export function isAuthConfigured(): boolean {
    return Boolean(process.env.AUTH_SECRET);
}

const usernameUpdateSchema = z.object({ user: z.object({ username: z.string().min(1) }) });

/** Session update payload sent by the Terms re-accept flow after Django records the acceptance. */
export const TERMS_ACCEPTED_UPDATE = { termsNeedsAcceptance: false };

function isTermsAcceptedUpdate(value: unknown): boolean {
    return (
        typeof value === 'object' && value !== null && (value as { termsNeedsAcceptance?: unknown }).termsNeedsAcceptance === false
    );
}

/**
 * Return `token` itself while its Django access token is valid, a refreshed copy
 * when it is about to expire, or null when the session must end.
 *
 * Session updates go through here too. Another request may have refreshed the
 * tokens since the server action started; the update must build on that shared
 * result, or it would write back a refresh token that is already spent.
 */
async function withFreshDjangoTokens(token: JWT): Promise<JWT | null> {
    if (!token.refreshToken || !token.accessTokenExpires) {
        return null;
    }

    if (Date.now() < token.accessTokenExpires - REFRESH_LEEWAY_MS) {
        return token;
    }

    const refreshed = await refreshTokens(token.refreshToken);

    if (refreshed.status === 'invalid') {
        return null;
    }

    if (refreshed.status === 'unavailable') {
        return token;
    }

    return {
        ...token,
        userId: refreshed.tokens.userId,
        email: refreshed.tokens.email,
        // Refreshed tokens copy the login-time claim, so keep the session's newer username.
        username: token.username || refreshed.tokens.username,
        isStaff: refreshed.tokens.isStaff,
        accessToken: refreshed.tokens.accessToken,
        refreshToken: refreshed.tokens.refreshToken,
        accessTokenExpires: refreshed.tokens.accessTokenExpires,
        termsNeedsAcceptance: refreshed.tokens.termsNeedsAcceptance,
    };
}

export const { handlers, auth, signIn, signOut, unstable_update } = NextAuth({
    session: { strategy: 'jwt', maxAge: SESSION_MAX_AGE_SECONDS },
    pages: { signIn: '/login', error: '/login' },
    logger: {
        error(error) {
            // Wrong passwords and unverified emails are expected outcomes, not server faults.
            if (!(error instanceof CredentialsSignin)) {
                console.error(error);
            }
        },
    },
    providers: [
        Credentials({
            id: 'credentials',
            name: 'Email and password',
            credentials: { email: {}, password: {} },
            async authorize(credentials) {
                const parsed = passwordCredentialsSchema.safeParse(credentials);

                if (!parsed.success) {
                    throw new DjangoSignInError('invalid_credentials');
                }

                return toUser(await loginWithPassword(parsed.data.email, parsed.data.password));
            },
        }),
        Credentials({
            id: 'passkey',
            name: 'Passkey',
            credentials: { challengeId: {}, credential: {} },
            async authorize(credentials) {
                const parsed = passkeyCredentialsSchema.safeParse(credentials);

                if (!parsed.success) {
                    throw new DjangoSignInError('passkey_failed');
                }

                let credential: unknown;

                try {
                    credential = JSON.parse(parsed.data.credential);
                } catch {
                    throw new DjangoSignInError('passkey_failed');
                }

                return toUser(await loginWithPasskey(parsed.data.challengeId, credential));
            },
        }),
    ],
    callbacks: {
        async jwt({ token, user, trigger, session }) {
            if (user) {
                markSessionChanged();

                return {
                    ...token,
                    userId: user.id,
                    email: user.email,
                    username: user.username ?? '',
                    isStaff: user.isStaff ?? false,
                    accessToken: user.accessToken,
                    refreshToken: user.refreshToken,
                    accessTokenExpires: user.accessTokenExpires,
                    termsNeedsAcceptance: user.termsNeedsAcceptance ?? false,
                };
            }

            const current = await withFreshDjangoTokens(token);

            if (current !== token) {
                markSessionChanged();
            }

            // Server actions call unstable_update after a username change or a Terms
            // acceptance; nothing else may edit the token.
            if (!current || trigger !== 'update') {
                return current;
            }

            /*
             * The accept server action only sends this after Django returned 201, so the
             * flag can clear now. Django recomputes the claim on the next token refresh.
             */
            if (isTermsAcceptedUpdate(session)) {
                return { ...current, termsNeedsAcceptance: false };
            }

            const update = usernameUpdateSchema.safeParse(session);

            return update.success ? { ...current, username: update.data.user.username } : current;
        },
        // Django tokens stay in the encrypted cookie; only identity reaches the browser.
        session({ session, token }) {
            session.user.id = token.userId ?? '';
            session.user.email = token.email ?? '';
            session.user.username = token.username ?? '';
            session.user.isStaff = token.isStaff ?? false;
            session.termsNeedsAcceptance = token.termsNeedsAcceptance ?? false;

            return session;
        },
    },
    events: {
        async signOut(message) {
            if ('token' in message && message.token?.accessToken && message.token.refreshToken) {
                await logout(message.token.accessToken, message.token.refreshToken);
            }
        },
    },
});

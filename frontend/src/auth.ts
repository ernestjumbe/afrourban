import NextAuth, { CredentialsSignin } from 'next-auth';
import type { User } from 'next-auth';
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

    const { userId, email, username, isStaff, accessToken, refreshToken, accessTokenExpires } = result.data;

    return { id: userId, email, username, isStaff, accessToken, refreshToken, accessTokenExpires };
}

export function isAuthConfigured(): boolean {
    return Boolean(process.env.AUTH_SECRET);
}

const usernameUpdateSchema = z.object({ user: z.object({ username: z.string().min(1) }) });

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
                return {
                    ...token,
                    userId: user.id,
                    email: user.email,
                    username: user.username ?? '',
                    isStaff: user.isStaff ?? false,
                    accessToken: user.accessToken,
                    refreshToken: user.refreshToken,
                    accessTokenExpires: user.accessTokenExpires,
                };
            }

            if (!token.refreshToken || !token.accessTokenExpires) {
                return null;
            }

            // Server actions call unstable_update after a username change; nothing else may edit the token.
            if (trigger === 'update') {
                const update = usernameUpdateSchema.safeParse(session);

                return update.success ? { ...token, username: update.data.user.username } : token;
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
            };
        },
        // Django tokens stay in the encrypted cookie; only identity reaches the browser.
        session({ session, token }) {
            session.user.id = token.userId ?? '';
            session.user.email = token.email ?? '';
            session.user.username = token.username ?? '';
            session.user.isStaff = token.isStaff ?? false;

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

'use server';

import { CredentialsSignin } from 'next-auth';

import { isAuthConfigured, signIn } from '@/auth';
import { fetchPasskeyLoginOptions } from '@/lib/auth/django';

import { loginFailureMessage, toLoginFailureCode } from './_lib/messages';
import { getSafeRedirectPath } from './_lib/redirect';
import { LoginInputSchema, PasskeyLoginInputSchema, toFieldErrors } from './_lib/schemas';
import type { LoginFailureCode, LoginResult, PasskeyOptionsResult } from './_lib/types';

function failure(code: LoginFailureCode): { success: false; error: string; code: LoginFailureCode } {
    return { success: false, error: loginFailureMessage(code), code };
}

async function startSession(
    provider: 'credentials' | 'passkey',
    credentials: Record<string, string>,
    callbackUrl: unknown,
): Promise<LoginResult> {
    if (!isAuthConfigured()) {
        return failure('configuration');
    }

    const redirectTo = getSafeRedirectPath(callbackUrl);

    try {
        await signIn(provider, { ...credentials, redirect: false, redirectTo });
    } catch (error) {
        return failure(error instanceof CredentialsSignin ? toLoginFailureCode(error.code) : 'unavailable');
    }

    return { success: true, redirectTo };
}

/**
 * Log in with email and password. Runs only on the Next.js server: credentials
 * are exchanged with Django there, and the resulting tokens are stored in the
 * encrypted session cookie rather than returned to the browser.
 */
export async function loginWithPassword(_prevState: unknown, formData: FormData): Promise<LoginResult> {
    const parsed = LoginInputSchema.safeParse({
        email: formData.get('email'),
        password: formData.get('password'),
    });

    if (!parsed.success) {
        return { success: false, errors: toFieldErrors(parsed.error) };
    }

    return startSession('credentials', parsed.data, formData.get('callbackUrl'));
}

/** Ask Django for a WebAuthn challenge to start a passkey login. */
export async function getPasskeyLoginOptions(): Promise<PasskeyOptionsResult> {
    if (!isAuthConfigured()) {
        return failure('configuration');
    }

    const result = await fetchPasskeyLoginOptions();

    return result.ok ? { success: true, ...result.data } : failure(result.code);
}

/** Complete a passkey login with the assertion produced by the browser. */
export async function loginWithPasskey(input: {
    challengeId: string;
    credential: string;
    callbackUrl?: string;
}): Promise<LoginResult> {
    const parsed = PasskeyLoginInputSchema.safeParse(input);

    if (!parsed.success) {
        return failure('passkey_failed');
    }

    return startSession('passkey', parsed.data, input.callbackUrl);
}

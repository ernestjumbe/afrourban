import type { LoginFailureCode } from './types';

const MESSAGES: Record<LoginFailureCode, string> = {
    invalid_credentials: 'That email and password do not match an active account.',
    email_not_verified: 'Verify your email address before logging in. Check your inbox for the verification link.',
    credential_not_found: 'That passkey is not registered with AfroUrban. Try your password instead.',
    credential_disabled: 'That passkey has been disabled. Log in with your password instead.',
    challenge_invalid: 'The passkey request expired. Please try again.',
    passkey_failed: 'We could not verify that passkey. Please try again or use your password.',
    rate_limited: 'Too many attempts. Please wait a moment and try again.',
    unavailable: 'Unable to connect. Please check your connection and try again.',
    configuration: 'Server configuration error. Please try again later.',
};

const KNOWN_CODES = new Set<string>(Object.keys(MESSAGES));

export function toLoginFailureCode(code: unknown): LoginFailureCode {
    return typeof code === 'string' && KNOWN_CODES.has(code) ? (code as LoginFailureCode) : 'unavailable';
}

export function loginFailureMessage(code: LoginFailureCode): string {
    return MESSAGES[code];
}

/*
 * A follow-up line for some failures. Django gives an inactive account the same
 * generic error as a wrong password, so this hint must not depend on knowing
 * which it was: it is shown for every invalid-credentials failure.
 */
const HINTS: Partial<Record<LoginFailureCode, string>> = {
    invalid_credentials: 'Asked to delete your account? The link in your deletion email restores it.',
};

export function loginFailureHint(code: LoginFailureCode): string | null {
    return HINTS[code] ?? null;
}

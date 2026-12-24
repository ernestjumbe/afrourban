'use client';

import Link from 'next/link';
import { type FormEvent, useState, useTransition } from 'react';

import { AuthMethodTabs, type AuthMethod } from '@/components/auth/auth-method-tabs';

import { getPasskeyLoginOptions, loginWithPasskey, loginWithPassword } from '../actions';
import { loginFailureHint } from '../_lib/messages';
import { LoginInputSchema, toFieldErrors } from '../_lib/schemas';
import type { LoginResult } from '../_lib/types';
import { getPasskeyAssertion, isWebAuthnSupported, type PasskeyRequestOptionsJSON } from '../_lib/webauthn';

const TAB_ORDER = ['password', 'passkey'] as const;

type LoginFormProps = {
    /** Same-site path to open after a successful login. */
    callbackUrl: string;
};

/**
 * Login form: email + password, or a passkey.
 *
 * `'use client'` boundary: owns form state, runs the browser WebAuthn
 * ceremony, and calls the login Server Actions. Credentials only ever travel
 * to the Next.js server, which talks to Django.
 */
export function LoginForm({ callbackUrl }: LoginFormProps) {
    const [authMethod, setAuthMethod] = useState<AuthMethod>('password');
    const [showPassword, setShowPassword] = useState(false);
    const [fieldErrors, setFieldErrors] = useState<Record<string, string[]>>({});
    const [formError, setFormError] = useState<string | null>(null);
    const [formHint, setFormHint] = useState<string | null>(null);
    const [isRedirecting, setIsRedirecting] = useState(false);
    const [isPending, startTransition] = useTransition();
    const isBusy = isPending || isRedirecting;

    function applyResult(result: LoginResult) {
        if (result.success) {
            setIsRedirecting(true);
            // Full navigation so the shell picks up the new session.
            window.location.assign(result.redirectTo);
            return;
        }

        if ('errors' in result) {
            setFieldErrors(result.errors);
            return;
        }

        setFormError(result.error);
        setFormHint(loginFailureHint(result.code));
    }

    function clearFormError() {
        setFormError(null);
        setFormHint(null);
    }

    function clearFieldError(field: string) {
        setFieldErrors((current) => {
            if (!current[field]) {
                return current;
            }

            const next = { ...current };
            delete next[field];

            return next;
        });
    }

    function changeMethod(method: AuthMethod) {
        setAuthMethod(method);
        setFieldErrors({});
        clearFormError();
    }

    function handlePasswordSubmit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();

        const formData = new FormData(event.currentTarget);
        const parsed = LoginInputSchema.safeParse({
            email: formData.get('email'),
            password: formData.get('password'),
        });

        clearFormError();

        if (!parsed.success) {
            setFieldErrors(toFieldErrors(parsed.error));
            return;
        }

        setFieldErrors({});
        startTransition(async () => {
            applyResult(await loginWithPassword(null, formData));
        });
    }

    function handlePasskeyLogin() {
        clearFormError();

        if (!isWebAuthnSupported()) {
            setFormError('This browser does not support passkeys. Log in with your password instead.');
            return;
        }

        startTransition(async () => {
            const options = await getPasskeyLoginOptions();

            if (!options.success) {
                setFormError(options.error);
                return;
            }

            let credential: string;

            try {
                credential = JSON.stringify(await getPasskeyAssertion(options.options as PasskeyRequestOptionsJSON));
            } catch {
                setFormError('Passkey sign-in was cancelled or timed out. Please try again.');
                return;
            }

            applyResult(await loginWithPasskey({ challengeId: options.challengeId, credential, callbackUrl }));
        });
    }

    return (
        <div className="registration-form">
            <h2 className="registration-form__title">Good to see you again.</h2>

            <div className="registration-form__tabs">
                <AuthMethodTabs value={authMethod} onChange={changeMethod} disabled={isBusy} order={TAB_ORDER} />
            </div>

            {authMethod === 'password' ? (
                <form onSubmit={handlePasswordSubmit} className="registration-form__fields" noValidate>
                    <input type="hidden" name="callbackUrl" value={callbackUrl} />

                    <div id="auth-panel" role="tabpanel" aria-label="Password login" className="password-panel">
                        <label className="registration-field">
                            <span className="registration-field__label">Email</span>
                            <div
                                className={
                                    fieldErrors.email
                                        ? 'registration-input-shell registration-input-shell--error'
                                        : 'registration-input-shell'
                                }
                            >
                                <input
                                    id="email"
                                    name="email"
                                    type="email"
                                    className="registration-input"
                                    placeholder="you@domain.com"
                                    autoComplete="email"
                                    aria-invalid={Boolean(fieldErrors.email)}
                                    disabled={isBusy}
                                    onChange={() => clearFieldError('email')}
                                />
                            </div>
                            {fieldErrors.email && (
                                <p className="registration-field__error" role="alert">
                                    {fieldErrors.email[0]}
                                </p>
                            )}
                        </label>

                        <label className="registration-field">
                            <span className="registration-field__label">Password</span>
                            <div
                                className={
                                    fieldErrors.password
                                        ? 'registration-input-shell registration-input-shell--error'
                                        : 'registration-input-shell'
                                }
                            >
                                <input
                                    id="password"
                                    name="password"
                                    type={showPassword ? 'text' : 'password'}
                                    className="registration-input"
                                    placeholder="Your password"
                                    autoComplete="current-password"
                                    aria-invalid={Boolean(fieldErrors.password)}
                                    disabled={isBusy}
                                    onChange={() => clearFieldError('password')}
                                />
                                <button
                                    type="button"
                                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                                    aria-pressed={showPassword}
                                    disabled={isBusy}
                                    onClick={() => setShowPassword((current) => !current)}
                                    className="password-panel__toggle"
                                >
                                    <EyeIcon crossed={showPassword} />
                                </button>
                            </div>
                            {fieldErrors.password && (
                                <p className="registration-field__error" role="alert">
                                    {fieldErrors.password[0]}
                                </p>
                            )}
                        </label>

                        <Link href="/password-reset" className="text-link inline-flex min-h-11 items-center justify-self-start">
                            Forgot your password?
                        </Link>
                    </div>

                    <FormError message={formError} hint={formHint} />

                    <button type="submit" disabled={isBusy} className="btn registration-submit">
                        {isBusy ? 'Logging in…' : 'Log in'}
                    </button>
                </form>
            ) : (
                <div className="registration-form__fields">
                    <div id="auth-panel" role="tabpanel" aria-label="Passkey login" className="passkey-panel">
                        <div className="passkey-panel__note">
                            <p>
                                Your device will ask for your fingerprint, face, or screen lock. Use this if you have already added a
                                passkey to your account.
                            </p>
                        </div>
                    </div>

                    <FormError message={formError} hint={formHint} />

                    <button type="button" disabled={isBusy} onClick={handlePasskeyLogin} className="btn registration-submit">
                        {isBusy ? 'Waiting for your passkey…' : 'Log in with a passkey'}
                    </button>
                </div>
            )}
        </div>
    );
}

function FormError({ message, hint }: { message: string | null; hint: string | null }) {
    if (!message) {
        return null;
    }

    return (
        <div className="registration-error-box" role="alert">
            <p>{message}</p>
            {hint && <p className="registration-error-box__hint">{hint}</p>}
        </div>
    );
}

function EyeIcon({ crossed }: { crossed: boolean }) {
    return (
        <svg
            aria-hidden="true"
            className="password-panel__icon"
            fill="none"
            stroke="currentColor"
            strokeWidth={1.5}
            viewBox="0 0 24 24"
        >
            <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M2.036 12.322a1.012 1.012 0 0 1 0-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178Z"
            />
            <path strokeLinecap="round" strokeLinejoin="round" d="M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
            {crossed && <path strokeLinecap="round" strokeLinejoin="round" d="M3 3l18 18" />}
        </svg>
    );
}

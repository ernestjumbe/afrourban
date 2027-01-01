'use client';

import {
    type ChangeEvent,
    type FormEvent,
    useCallback,
    useRef,
    useState,
    useTransition,
} from 'react';

import { AuthMethodTabs } from '@/components/auth/auth-method-tabs';

import { DOB_TOO_YOUNG_MESSAGE, MINIMUM_AGE } from '@/lib/date-of-birth';

import { registerUser } from '../actions';
import type { AuthMethod, RegisterResult } from '../_lib/types';
import { RegistrationInputSchema } from '../_lib/schemas';
import { PasskeyTab } from './PasskeyTab';
import { PasswordTab } from './PasswordTab';
import { RegistrationSuccess } from './RegistrationSuccess';

/**
 * Registration form component.
 *
 * Orchestrates client-side form state, validation, tab switching,
 * and submission via the `registerUser` Server Action.
 *
 * `'use client'` boundary: uses React state, event handlers,
 * and `useActionState` for Server Action integration.
 */
type RegistrationFormProps = {
    /** Current Terms of Service version label, or null when none is published. */
    termsVersion: string | null;
    /** The question of the day that led here, or null. Only used to count new accounts. */
    questionId?: number | null;
};

export function RegistrationForm({ termsVersion, questionId = null }: RegistrationFormProps) {
    const formRef = useRef<HTMLFormElement>(null);
    const [authMethod, setAuthMethod] = useState<AuthMethod>('passkey');
    const [password, setPassword] = useState('');
    const [passwordConfirm, setPasswordConfirm] = useState('');
    const [showPassword, setShowPassword] = useState(false);
    const [showPasswordConfirm, setShowPasswordConfirm] = useState(false);
    const [acceptedTerms, setAcceptedTerms] = useState(false);
    const [clientErrors, setClientErrors] = useState<Record<string, string[]>>(
        {},
    );

    const [state, setState] = useState<RegisterResult | null>(null);
    const [isPending, startTransition] = useTransition();

    // Clear client errors when fields change
    const clearFieldError = useCallback((field: string) => {
        setClientErrors((prev) => {
            if (!prev[field]) return prev;
            const next = { ...prev };
            delete next[field];
            return next;
        });
    }, []);

    // ------------------------------------------------------------------
    // Client-side validation before submit
    // ------------------------------------------------------------------
    function handleSubmit(e: FormEvent<HTMLFormElement>) {
        e.preventDefault();

        const parsed = RegistrationInputSchema.safeParse({
            username: formRef.current?.username?.value ?? '',
            email: formRef.current?.email?.value ?? '',
            dateOfBirth: formRef.current?.dateOfBirth?.value ?? '',
            password,
            passwordConfirm,
            authMethod,
            acceptedTerms,
        });

        if (!parsed.success) {
            const errors: Record<string, string[]> = {};
            for (const issue of parsed.error.issues) {
                const key = issue.path[0] as string;
                if (!errors[key]) errors[key] = [];
                errors[key].push(issue.message);
            }
            setClientErrors(errors);
            return;
        }

        // Clear client errors on valid submission
        setClientErrors({});

        // Submit to Server Action
        const formData = new FormData(e.currentTarget);
        startTransition(async () => {
            const result = await registerUser(
                null as unknown as RegisterResult,
                formData,
            );
            setState(result);
        });
    }

    // ------------------------------------------------------------------
    // Handle success state
    // ------------------------------------------------------------------
    if (state?.success && state.data) {
        return <RegistrationSuccess email={state.data.email} />;
    }

    // ------------------------------------------------------------------
    // Merge client + server errors for display
    // ------------------------------------------------------------------
    const displayErrors = { ...clientErrors };
    if (state && !state.success && 'errors' in state && state.errors) {
        for (const [key, messages] of Object.entries(state.errors)) {
            if (!displayErrors[key]) displayErrors[key] = [];
            displayErrors[key].push(...messages);
        }
    }
    const formError =
        state && !state.success && 'error' in state && state.error ? state.error : null;

    // ------------------------------------------------------------------
    // Render
    // ------------------------------------------------------------------
    return (
        <div className="registration-form">
            <h2 className="registration-form__title">
                Pick how you want to sign in.
            </h2>

            <div className="registration-form__tabs">
                <AuthMethodTabs
                    value={authMethod}
                    onChange={setAuthMethod}
                    disabled={isPending}
                />
            </div>

            <form
                ref={formRef}
                // Sent before the page is ready, the form must never put its values in the address.
                method="post"
                onSubmit={handleSubmit}
                className="registration-form__fields"
                noValidate
            >
                {/* Hidden fields for Server Action */}
                <input type="hidden" name="authMethod" value={authMethod} />
                <input
                    type="hidden"
                    name="acceptedTerms"
                    value={acceptedTerms ? 'true' : 'false'}
                />
                <input type="hidden" name="termsVersion" value={termsVersion ?? ''} />
                {questionId ? <input type="hidden" name="question" value={questionId} /> : null}

                {/* Username */}
                <label className="registration-field">
                    <span className="registration-field__label">
                        Username
                    </span>
                    <div
                        className={displayErrors.username ? 'registration-input-shell registration-input-shell--error' : 'registration-input-shell'}
                    >
                        <svg
                            aria-hidden="true"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth={1.5}
                            viewBox="0 0 24 24"
                        >
                            <path
                                strokeLinecap="round"
                                strokeLinejoin="round"
                                d="M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.501 20.118a7.5 7.5 0 0 1 14.998 0A17.933 17.933 0 0 1 12 21.75c-2.676 0-5.216-.584-7.499-1.632Z"
                            />
                        </svg>
                        <input
                            id="username"
                            name="username"
                            type="text"
                            className="registration-input"
                            placeholder="kwame_mensah"
                            autoComplete="username"
                            onChange={() => clearFieldError('username')}
                        />
                    </div>
                    {displayErrors.username && (
                        <p className="registration-field__error" role="alert">
                            {displayErrors.username[0]}
                        </p>
                    )}
                    <p className="registration-field__hint">
                        3–30 characters. Letters, numbers, underscores and dots.
                    </p>
                </label>

                <label className="registration-field">
                    <span className="registration-field__label">
                        Email
                    </span>
                    <div
                        className={displayErrors.email ? 'registration-input-shell registration-input-shell--error' : 'registration-input-shell'}
                    >
                        <svg
                            aria-hidden="true"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth={1.5}
                            viewBox="0 0 24 24"
                        >
                            <path
                                strokeLinecap="round"
                                strokeLinejoin="round"
                                d="M21.75 6.75v10.5a2.25 2.25 0 0 1-2.25 2.25h-15a2.25 2.25 0 0 1-2.25-2.25V6.75m19.5 0A2.25 2.25 0 0 0 19.5 4.5h-15a2.25 2.25 0 0 0-2.25 2.25m19.5 0v.243a2.25 2.25 0 0 1-1.07 1.916l-7.5 4.615a2.25 2.25 0 0 1-2.36 0L3.32 8.91a2.25 2.25 0 0 1-1.07-1.916V6.75"
                            />
                        </svg>
                        <input
                            id="email"
                            name="email"
                            type="email"
                            className="registration-input"
                            placeholder="you@domain.com"
                            autoComplete="email"
                            onChange={() => clearFieldError('email')}
                        />
                    </div>
                    {displayErrors.email && (
                        <p className="registration-field__error" role="alert">
                            {displayErrors.email[0]}
                        </p>
                    )}
                    <p className="registration-field__hint">
                        We use this for account recovery only.
                    </p>
                </label>

                {/* Date of birth, for passkey and password alike */}
                <div className="registration-field">
                    <label htmlFor="dateOfBirth" className="registration-field__label">
                        Date of birth
                    </label>
                    <div
                        className={displayErrors.dateOfBirth ? 'registration-input-shell registration-input-shell--error' : 'registration-input-shell'}
                    >
                        <input
                            id="dateOfBirth"
                            name="dateOfBirth"
                            type="date"
                            className="registration-input"
                            autoComplete="bday"
                            required
                            aria-describedby={
                                displayErrors.dateOfBirth
                                    ? 'dateOfBirth-hint dateOfBirth-error'
                                    : 'dateOfBirth-hint'
                            }
                            aria-invalid={Boolean(displayErrors.dateOfBirth)}
                            onChange={() => clearFieldError('dateOfBirth')}
                        />
                    </div>
                    {displayErrors.dateOfBirth && (
                        <p id="dateOfBirth-error" className="registration-field__error" role="alert">
                            {displayErrors.dateOfBirth[0]}
                        </p>
                    )}
                    <p id="dateOfBirth-hint" className="registration-field__hint">
                        {/* The error already says the first part. */}
                        {displayErrors.dateOfBirth?.[0] === DOB_TOO_YOUNG_MESSAGE ? '' : `You must be at least ${MINIMUM_AGE}. `}
                        We never show your date of birth to others.
                    </p>
                </div>

                {/* Password / Passkey panel */}
                {authMethod === 'passkey' ? (
                    <PasskeyTab
                        disabled={isPending}
                        error={displayErrors._form?.[0] ?? null}
                    />
                ) : (
                    <PasswordTab
                        password={password}
                        passwordConfirm={passwordConfirm}
                        onPasswordChange={(v) => {
                            setPassword(v);
                            clearFieldError('password');
                        }}
                        onPasswordConfirmChange={(v) => {
                            setPasswordConfirm(v);
                            clearFieldError('passwordConfirm');
                        }}
                        showPassword={showPassword}
                        showPasswordConfirm={showPasswordConfirm}
                        onTogglePassword={() => setShowPassword((v) => !v)}
                        onTogglePasswordConfirm={() =>
                            setShowPasswordConfirm((v) => !v)
                        }
                        errors={displayErrors}
                        disabled={isPending}
                    />
                )}

                {/* Terms checkbox */}
                <label className="registration-terms">
                    <input
                        type="checkbox"
                        name="acceptedTermsCheckbox"
                        checked={acceptedTerms}
                        onChange={(e: ChangeEvent<HTMLInputElement>) => {
                            setAcceptedTerms(e.target.checked);
                            clearFieldError('acceptedTerms');
                        }}
                        className={displayErrors.acceptedTerms ? 'registration-terms__checkbox registration-terms__checkbox--error' : 'registration-terms__checkbox'}
                    />
                    <span>
                        I agree to the{' '}
                        <a href="/legal/terms" target="_blank" rel="noopener">
                            Terms of Service
                        </a>{' '}
                        and acknowledge the{' '}
                        <a href="/legal/privacy" target="_blank" rel="noopener">
                            Privacy Policy
                        </a>
                        .
                    </span>
                </label>
                {displayErrors.acceptedTerms && (
                    <p className="registration-field__error" role="alert">
                        {displayErrors.acceptedTerms[0]}
                    </p>
                )}

                {/* Form-level error (network, unexpected) */}
                {formError && (
                    <div
                        className="registration-error-box"
                        role="alert"
                    >
                        <p>{formError}</p>
                    </div>
                )}

                <button
                    type="submit"
                    disabled={isPending}
                    className="btn registration-submit"
                >
                    {isPending ? (
                        <>
                            <svg
                                aria-hidden="true"
                                className="registration-submit__spinner"
                                fill="none"
                                viewBox="0 0 24 24"
                            >
                                <circle
                                    className="opacity-25"
                                    cx="12"
                                    cy="12"
                                    r="10"
                                    stroke="currentColor"
                                    strokeWidth="4"
                                />
                                <path
                                    className="opacity-75"
                                    fill="currentColor"
                                    d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
                                />
                            </svg>
                            Creating your account…
                        </>
                    ) : (
                        'Create account'
                    )}
                </button>
            </form>
        </div>
    );
}

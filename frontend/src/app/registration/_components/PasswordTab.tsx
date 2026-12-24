'use client';

import type { ChangeEvent } from 'react';

type PasswordTabProps = {
    /** Current password value */
    password: string;
    /** Current confirm password value */
    passwordConfirm: string;
    /** Called when password input changes */
    onPasswordChange: (value: string) => void;
    /** Called when confirm password input changes */
    onPasswordConfirmChange: (value: string) => void;
    /** Whether to show the password in plain text */
    showPassword: boolean;
    /** Whether to show the confirm password in plain text */
    showPasswordConfirm: boolean;
    /** Called to toggle password visibility */
    onTogglePassword: () => void;
    /** Called to toggle confirm password visibility */
    onTogglePasswordConfirm: () => void;
    /** Field-level error messages */
    errors?: Record<string, string[]>;
    /** Whether the form is submitting */
    disabled?: boolean;
};

/**
 * Password authentication tab content.
 *
 * Renders password + confirm-password inputs with show/hide toggles
 * for the registration form. Used when the user selects "Password" mode
 * on the registration form.
 *
 * `'use client'` boundary: uses controlled input state and event handlers.
 */
export function PasswordTab({
    password,
    passwordConfirm,
    onPasswordChange,
    onPasswordConfirmChange,
    showPassword,
    showPasswordConfirm,
    onTogglePassword,
    onTogglePasswordConfirm,
    errors = {},
    disabled = false,
}: PasswordTabProps) {
    return (
        <div
            id="auth-panel"
            role="tabpanel"
            aria-label="Password authentication"
            className="password-panel"
        >
            <label className="registration-field">
                <span className="registration-field__label">
                    Password
                </span>
                <div
                    className={errors.password ? 'registration-input-shell registration-input-shell--error' : 'registration-input-shell'}
                >
                    <input
                        id="password"
                        name="password"
                        type={showPassword ? 'text' : 'password'}
                        className="registration-input"
                        placeholder="Create a password"
                        autoComplete="new-password"
                        value={password}
                        disabled={disabled}
                        onChange={(e: ChangeEvent<HTMLInputElement>) =>
                            onPasswordChange(e.target.value)
                        }
                    />
                    <button
                        type="button"
                        aria-label={
                            showPassword ? 'Hide password' : 'Show password'
                        }
                        disabled={disabled}
                        onClick={onTogglePassword}
                        className="password-panel__toggle"
                    >
                        {showPassword ? (
                            <EyeOffIcon />
                        ) : (
                            <EyeIcon />
                        )}
                    </button>
                </div>
                {errors.password && (
                    <p className="registration-field__error" role="alert">
                        {errors.password[0]}
                    </p>
                )}
                <p className="registration-field__hint">
                    At least 8 characters.
                </p>
            </label>

            <label className="registration-field">
                <span className="registration-field__label">
                    Confirm password
                </span>
                <div
                    className={errors.passwordConfirm ? 'registration-input-shell registration-input-shell--error' : 'registration-input-shell'}
                >
                    <input
                        id="passwordConfirm"
                        name="passwordConfirm"
                        type={showPasswordConfirm ? 'text' : 'password'}
                        className="registration-input"
                        placeholder="Confirm your password"
                        autoComplete="new-password"
                        value={passwordConfirm}
                        disabled={disabled}
                        onChange={(e: ChangeEvent<HTMLInputElement>) =>
                            onPasswordConfirmChange(e.target.value)
                        }
                    />
                    <button
                        type="button"
                        aria-label={
                            showPasswordConfirm
                                ? 'Hide password'
                                : 'Show password'
                        }
                        disabled={disabled}
                        onClick={onTogglePasswordConfirm}
                        className="password-panel__toggle"
                    >
                        {showPasswordConfirm ? (
                            <EyeOffIcon />
                        ) : (
                            <EyeIcon />
                        )}
                    </button>
                </div>
                {errors.passwordConfirm && (
                    <p className="registration-field__error" role="alert">
                        {errors.passwordConfirm[0]}
                    </p>
                )}
            </label>
        </div>
    );
}

// ---------------------------------------------------------------------------
// Inline SVG icons (no external dependency required)
// ---------------------------------------------------------------------------

function EyeIcon() {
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
            <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z"
            />
        </svg>
    );
}

function EyeOffIcon() {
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
                d="M3.98 8.223A10.477 10.477 0 0 0 1.934 12C3.226 16.338 7.244 19.5 12 19.5c.993 0 1.953-.138 2.863-.395M6.228 6.228A10.451 10.451 0 0 1 12 4.5c4.756 0 8.773 3.162 10.065 7.498a10.522 10.522 0 0 1-4.293 5.774M6.228 6.228 3 3m3.228 3.228 3.65 3.65m7.894 7.894L21 21m-3.228-3.228-3.65-3.65m0 0a3 3 0 1 0-4.243-4.243m4.242 4.242L9.88 9.88"
            />
        </svg>
    );
}

'use client';

type PasskeyTabProps = {
    /** Whether the form is currently submitting */
    disabled?: boolean;
    /** Error message from a failed passkey registration attempt */
    error?: string | null;
};

/**
 * Passkey authentication tab content.
 *
 * When the user clicks "Create account" in passkey mode, the Server Action
 * creates the user account and then the client-side WebAuthn ceremony begins.
 * This component displays the passkey prompt UI and any error state.
 *
 * The actual WebAuthn `navigator.credentials.create()` call is orchestrated
 * by the parent `RegistrationForm` component after the Server Action succeeds.
 */
export function PasskeyTab({ disabled = false, error = null }: PasskeyTabProps) {
    return (
        <div
            id="auth-panel"
            role="tabpanel"
            aria-label="Passkey authentication"
            className="passkey-panel"
        >
            <div className="passkey-panel__note">
                <p>
                    Your device will prompt you to create a passkey using your
                    fingerprint, face, or screen lock. This is the most secure
                    way to protect your account.
                </p>
            </div>

            <div className="passkey-panel__status">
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
                        d="M9 12.75 11.25 15 15 9.75m-3-7.036A11.959 11.959 0 0 1 3.598 6 11.99 11.99 0 0 0 3 9.749c0 5.592 3.824 10.29 9 11.623 5.176-1.332 9-6.03 9-11.622 0-1.31-.21-2.571-.598-3.751h-.152c-3.196 0-6.1-1.248-8.25-3.285Z"
                    />
                </svg>
                <div>
                    <p className="passkey-panel__status-title">
                        {disabled
                            ? 'Creating your account…'
                            : 'Passkey ready'}
                    </p>
                    <p className="passkey-panel__status-body">
                        {disabled
                            ? 'Your browser will open a secure prompt.'
                            : 'Click "Create account" to start.'}
                    </p>
                </div>
            </div>

            {/* Error state */}
            {error && (
                <div
                    className="registration-error-box"
                    role="alert"
                >
                    <p>{error}</p>
                </div>
            )}
        </div>
    );
}

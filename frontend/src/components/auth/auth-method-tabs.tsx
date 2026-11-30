'use client';

export type AuthMethod = 'passkey' | 'password';

type AuthMethodTabsProps = {
    /** Currently selected authentication method */
    value: AuthMethod;
    /** Called when the user clicks a tab */
    onChange: (method: AuthMethod) => void;
    /** Whether the form is currently submitting (tabs are disabled) */
    disabled?: boolean;
    /** Left-to-right tab order */
    order?: readonly AuthMethod[];
};

const TAB_LABELS: Record<AuthMethod, string> = {
    passkey: 'Passkey',
    password: 'Password',
};

const DEFAULT_ORDER: readonly AuthMethod[] = ['passkey', 'password'];

/**
 * Tab switcher for Passkey / Password authentication methods, shared by the
 * registration and login pages.
 *
 * Renders pill-shaped tabs in the Design 4 style:
 * - Active tab: gold background, dark text
 * - Inactive tab: translucent white text
 */
export function AuthMethodTabs({ value, onChange, disabled = false, order = DEFAULT_ORDER }: AuthMethodTabsProps) {
    return (
        <div className="auth-method-tabs" role="tablist" aria-label="Authentication method">
            {order.map((method) => (
                <button
                    key={method}
                    type="button"
                    role="tab"
                    aria-selected={value === method}
                    aria-controls="auth-panel"
                    disabled={disabled}
                    onClick={() => onChange(method)}
                    className={value === method ? 'auth-method-tabs__tab auth-method-tabs__tab--active' : 'auth-method-tabs__tab'}
                >
                    {TAB_LABELS[method]}
                </button>
            ))}
        </div>
    );
}

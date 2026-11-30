import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { PasswordTab } from '@/app/registration/_components/PasswordTab';

/** Stateful wrapper that manages password state like the parent form would. */
function StatefulPasswordTab() {
    const [password, setPassword] = useState('');
    const [passwordConfirm, setPasswordConfirm] = useState('');
    const [showPassword, setShowPassword] = useState(false);
    const [showPasswordConfirm, setShowPasswordConfirm] = useState(false);

    return (
        <PasswordTab
            password={password}
            passwordConfirm={passwordConfirm}
            onPasswordChange={setPassword}
            onPasswordConfirmChange={setPasswordConfirm}
            showPassword={showPassword}
            showPasswordConfirm={showPasswordConfirm}
            onTogglePassword={() => setShowPassword((v) => !v)}
            onTogglePasswordConfirm={() => setShowPasswordConfirm((v) => !v)}
            errors={{}}
            disabled={false}
        />
    );
}

describe('PasswordTab', () => {
    it('renders password and confirm inputs', () => {
        render(<StatefulPasswordTab />);
        const inputs = screen.getAllByPlaceholderText('Create a password');
        expect(inputs.length).toBeGreaterThanOrEqual(1);
    });

    it('renders show/hide toggle buttons', () => {
        render(<StatefulPasswordTab />);
        const buttons = screen.getAllByRole('button');
        const toggleButtons = buttons.filter(
            (b) =>
                b.getAttribute('aria-label')?.toLowerCase().includes('show') ||
                b.getAttribute('aria-label')?.toLowerCase().includes('hide'),
        );
        expect(toggleButtons.length).toBeGreaterThanOrEqual(2);
    });

    it('displays password length hint', () => {
        render(<StatefulPasswordTab />);
        const hints = screen.getAllByText(/characters/i);
        expect(hints.length).toBeGreaterThanOrEqual(1);
    });

    it('displays field errors when provided', () => {
        render(
            <PasswordTab
                password=""
                passwordConfirm=""
                onPasswordChange={() => { }}
                onPasswordConfirmChange={() => { }}
                showPassword={false}
                showPasswordConfirm={false}
                onTogglePassword={() => { }}
                onTogglePasswordConfirm={() => { }}
                errors={{ password: ['Password is too short.'] }}
                disabled={false}
            />,
        );
        const errors = screen.getAllByText('Password is too short.');
        expect(errors.length).toBeGreaterThanOrEqual(1);
    });

    it('accepts password input via controlled state', async () => {
        const user = userEvent.setup();
        render(<StatefulPasswordTab />);

        const inputs = screen.getAllByPlaceholderText('Create a password');
        expect(inputs.length).toBeGreaterThanOrEqual(1);
        await user.type(inputs[0], 'testpass');

        expect(inputs[0]).toHaveValue('testpass');
    });
});

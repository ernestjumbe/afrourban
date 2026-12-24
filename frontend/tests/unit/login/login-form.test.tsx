import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const actions = vi.hoisted(() => ({
    loginWithPassword: vi.fn(),
    loginWithPasskey: vi.fn(),
    getPasskeyLoginOptions: vi.fn(),
}));

vi.mock('@/app/login/actions', () => actions);

import { LoginForm } from '@/app/login/_components/LoginForm';

describe('LoginForm', () => {
    const assign = vi.fn();

    beforeEach(() => {
        Object.values(actions).forEach((action) => action.mockReset());
        assign.mockReset();
        vi.stubGlobal('location', { ...window.location, assign });
    });

    afterEach(() => {
        cleanup();
        vi.unstubAllGlobals();
    });

    it('defaults to password login and validates before calling the server', async () => {
        const user = userEvent.setup();

        render(<LoginForm callbackUrl="/" />);

        expect(screen.getByRole('tab', { name: 'Password' })).toHaveAttribute('aria-selected', 'true');

        await user.click(screen.getByRole('button', { name: 'Log in' }));

        expect(screen.getByText('Enter your email address')).toBeInTheDocument();
        expect(screen.getByText('Enter your password')).toBeInTheDocument();
        expect(actions.loginWithPassword).not.toHaveBeenCalled();
    });

    it('links to password reset from the password tab only', async () => {
        const user = userEvent.setup();

        render(<LoginForm callbackUrl="/" />);

        const link = screen.getByRole('link', { name: 'Forgot your password?' });
        expect(link).toHaveAttribute('href', '/password-reset');
        expect(link.closest('label')).toBeNull();

        await user.click(screen.getByRole('tab', { name: 'Passkey' }));

        expect(screen.queryByRole('link', { name: 'Forgot your password?' })).not.toBeInTheDocument();
    });

    it('submits credentials and navigates to the destination on success', async () => {
        const user = userEvent.setup();

        actions.loginWithPassword.mockResolvedValue({ success: true, redirectTo: '/saved' });
        render(<LoginForm callbackUrl="/saved" />);

        await user.type(screen.getByLabelText('Email'), 'kwame@example.com');
        await user.type(screen.getByLabelText('Password'), 'secret-pass');
        await user.click(screen.getByRole('button', { name: 'Log in' }));

        const formData = actions.loginWithPassword.mock.calls[0][1] as FormData;

        expect(Object.fromEntries(formData)).toEqual({
            callbackUrl: '/saved',
            email: 'kwame@example.com',
            password: 'secret-pass',
        });
        await vi.waitFor(() => expect(assign).toHaveBeenCalledWith('/saved'));
    });

    it('shows the server error and stays on the page when login fails', async () => {
        const user = userEvent.setup();

        actions.loginWithPassword.mockResolvedValue({
            success: false,
            code: 'invalid_credentials',
            error: 'That email and password do not match an active account.',
        });
        render(<LoginForm callbackUrl="/" />);

        await user.type(screen.getByLabelText('Email'), 'kwame@example.com');
        await user.type(screen.getByLabelText('Password'), 'wrong-pass');
        await user.click(screen.getByRole('button', { name: 'Log in' }));

        expect(await screen.findByRole('alert')).toHaveTextContent('do not match an active account');
        // Shown for every invalid-credentials failure, so it reveals nothing about the account.
        expect(screen.getByRole('alert')).toHaveTextContent('The link in your deletion email restores it.');
        expect(assign).not.toHaveBeenCalled();
        expect(screen.getByRole('button', { name: 'Log in' })).toBeEnabled();
    });

    it('shows no deletion hint for other failures', async () => {
        const user = userEvent.setup();

        actions.loginWithPassword.mockResolvedValue({
            success: false,
            code: 'rate_limited',
            error: 'Too many attempts. Please wait a moment and try again.',
        });
        render(<LoginForm callbackUrl="/" />);

        await user.type(screen.getByLabelText('Email'), 'kwame@example.com');
        await user.type(screen.getByLabelText('Password'), 'wrong-pass');
        await user.click(screen.getByRole('button', { name: 'Log in' }));

        expect(await screen.findByRole('alert')).toHaveTextContent('Too many attempts');
        expect(screen.getByRole('alert')).not.toHaveTextContent('deletion email');
    });

    it('toggles password visibility', async () => {
        const user = userEvent.setup();

        render(<LoginForm callbackUrl="/" />);

        const password = screen.getByLabelText('Password');

        expect(password).toHaveAttribute('type', 'password');
        await user.click(screen.getByRole('button', { name: 'Show password' }));
        expect(password).toHaveAttribute('type', 'text');
    });

    it('tells the user when the browser cannot use passkeys', async () => {
        const user = userEvent.setup();

        render(<LoginForm callbackUrl="/" />);

        await user.click(screen.getByRole('tab', { name: 'Passkey' }));
        await user.click(screen.getByRole('button', { name: 'Log in with a passkey' }));

        expect(await screen.findByRole('alert')).toHaveTextContent('does not support passkeys');
        expect(actions.getPasskeyLoginOptions).not.toHaveBeenCalled();
    });

    it('runs the passkey ceremony and signs in with the assertion', async () => {
        const user = userEvent.setup();
        const get = vi.fn().mockResolvedValue({
            id: 'AQID',
            rawId: new Uint8Array([1, 2, 3]).buffer,
            type: 'public-key',
            authenticatorAttachment: null,
            getClientExtensionResults: () => ({}),
            response: {
                clientDataJSON: new Uint8Array([4]).buffer,
                authenticatorData: new Uint8Array([5]).buffer,
                signature: new Uint8Array([6]).buffer,
                userHandle: null,
            },
        });

        vi.stubGlobal('PublicKeyCredential', class {});
        vi.stubGlobal('navigator', { ...window.navigator, credentials: { get } });
        actions.getPasskeyLoginOptions.mockResolvedValue({ success: true, challengeId: 'abc', options: { challenge: 'AQID' } });
        actions.loginWithPasskey.mockResolvedValue({ success: true, redirectTo: '/' });

        render(<LoginForm callbackUrl="/" />);

        await user.click(screen.getByRole('tab', { name: 'Passkey' }));
        await user.click(screen.getByRole('button', { name: 'Log in with a passkey' }));

        await vi.waitFor(() => expect(assign).toHaveBeenCalledWith('/'));

        const input = actions.loginWithPasskey.mock.calls[0][0];

        expect(input).toMatchObject({ challengeId: 'abc', callbackUrl: '/' });
        expect(JSON.parse(input.credential)).toMatchObject({ id: 'AQID', rawId: 'AQID', response: { signature: 'Bg' } });
    });
});

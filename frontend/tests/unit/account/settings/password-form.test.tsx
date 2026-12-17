import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('@/app/account/settings/actions', () => ({
    changePassword: vi.fn(async () => ({
        status: 'error',
        message: 'Please check the highlighted fields.',
        fieldErrors: {
            old_password: ['Current password is incorrect.'],
            new_password: ['This password is too common.'],
        },
    })),
    changeUsername: vi.fn(),
}));

import { PasswordForm } from '@/app/account/settings/_components/PasswordForm';

afterEach(() => {
    cleanup();
});

describe('PasswordForm', () => {
    it('labels the fields with the right autocomplete hints', () => {
        render(<PasswordForm />);

        expect(screen.getByLabelText('Current password')).toHaveAttribute('autocomplete', 'current-password');
        expect(screen.getByLabelText('New password')).toHaveAttribute('autocomplete', 'new-password');
        expect(screen.getByLabelText('Confirm new password')).toHaveAttribute('autocomplete', 'new-password');
    });

    it('shows field errors linked to their inputs', async () => {
        render(<PasswordForm />);

        fireEvent.click(screen.getByRole('button', { name: 'Change password' }));

        await waitFor(() => expect(screen.getByText('Current password is incorrect.')).toBeInTheDocument());

        const current = screen.getByLabelText('Current password');
        expect(current).toHaveAttribute('aria-invalid', 'true');
        expect(current.getAttribute('aria-describedby')).toContain('settings-old-password-error');
        expect(screen.getByText('Current password is incorrect.').parentElement).toHaveAttribute(
            'id',
            'settings-old-password-error',
        );
        expect(screen.getByLabelText('New password').getAttribute('aria-describedby')).toContain(
            'settings-new-password-error',
        );
        expect(screen.getByRole('alert')).toHaveTextContent('Please check the highlighted fields.');
        expect(screen.getByLabelText('Confirm new password')).not.toHaveAttribute('aria-invalid');
    });
});

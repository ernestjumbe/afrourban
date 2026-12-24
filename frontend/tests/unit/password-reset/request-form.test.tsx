import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const requestPasswordResetAction = vi.hoisted(() => vi.fn());

vi.mock('@/app/password-reset/actions', () => ({ requestPasswordResetAction }));

import { RequestResetForm } from '@/app/password-reset/_components/RequestResetForm';

async function submit() {
    const user = userEvent.setup();

    render(<RequestResetForm />);
    await user.type(screen.getByLabelText('Email'), 'ama@example.com');
    await user.click(screen.getByRole('button', { name: 'Send reset link' }));
}

describe('RequestResetForm', () => {
    beforeEach(() => requestPasswordResetAction.mockReset());
    afterEach(cleanup);

    it('replaces the form with one message that does not confirm the account', async () => {
        requestPasswordResetAction.mockResolvedValue({ status: 'sent' });

        await submit();

        expect(await screen.findByRole('status')).toHaveTextContent('Check your email. If an account uses that address');
        expect(screen.queryByLabelText('Email')).not.toBeInTheDocument();
        expect(requestPasswordResetAction.mock.calls[0]![1].get('email')).toBe('ama@example.com');
    });

    it('shows a field error and keeps the address', async () => {
        requestPasswordResetAction.mockResolvedValue({
            status: 'error',
            email: 'ama@example.com',
            emailErrors: ['Enter a valid email address.'],
        });

        await submit();

        expect(await screen.findByText('Enter a valid email address.')).toBeInTheDocument();
        expect(screen.getByLabelText('Email')).toHaveValue('ama@example.com');
        expect(screen.getByLabelText('Email')).toHaveAttribute('aria-invalid', 'true');
    });

    it('says when the server is unavailable', async () => {
        requestPasswordResetAction.mockResolvedValue({ status: 'error', email: 'ama@example.com', message: 'Try again.' });

        await submit();

        expect(await screen.findByRole('alert')).toHaveTextContent('Try again.');
        expect(screen.getByRole('button', { name: 'Send reset link' })).toBeEnabled();
    });
});

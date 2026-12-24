import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const confirmPasswordResetAction = vi.hoisted(() => vi.fn());

vi.mock('@/app/password-reset/confirm/actions', () => ({ confirmPasswordResetAction }));

import { ConfirmResetForm } from '@/app/password-reset/confirm/_components/ConfirmResetForm';
import ConfirmPasswordResetPage, { metadata } from '@/app/password-reset/confirm/page';

async function submit() {
    const user = userEvent.setup();

    render(<ConfirmResetForm token="MQ:abc-def" />);
    await user.type(screen.getByLabelText('New password'), 'Fresh-Loom-1');
    await user.type(screen.getByLabelText('Confirm new password'), 'Fresh-Loom-1');
    await user.click(screen.getByRole('button', { name: 'Set new password' }));
}

describe('ConfirmResetForm', () => {
    beforeEach(() => confirmPasswordResetAction.mockReset());
    afterEach(cleanup);

    it('sends the token only when the form is submitted, then offers login', async () => {
        confirmPasswordResetAction.mockResolvedValue({ status: 'changed' });
        render(<ConfirmResetForm token="unused" />);
        expect(confirmPasswordResetAction).not.toHaveBeenCalled();
        cleanup();

        await submit();

        expect(await screen.findByRole('status')).toHaveTextContent('Your password is changed.');
        expect(screen.getByRole('link', { name: 'Log in' })).toHaveAttribute('href', '/login');
        expect(confirmPasswordResetAction.mock.calls[0]![1].get('token')).toBe('MQ:abc-def');
    });

    it('offers a new link when this one no longer works', async () => {
        confirmPasswordResetAction.mockResolvedValue({ status: 'invalid-link' });

        await submit();

        expect(await screen.findByRole('alert')).toHaveTextContent('This link no longer works.');
        expect(screen.getByRole('link', { name: 'Get a new link' })).toHaveAttribute('href', '/password-reset');
        expect(screen.queryByLabelText('New password')).not.toBeInTheDocument();
    });

    it('shows password errors under the field and keeps the form', async () => {
        confirmPasswordResetAction.mockResolvedValue({ status: 'error', fieldErrors: { password: ['Too common.'] } });

        await submit();

        expect(await screen.findByText('Too common.')).toBeInTheDocument();
        expect(screen.getByLabelText('New password')).toHaveAttribute('aria-invalid', 'true');
        expect(screen.getByRole('button', { name: 'Set new password' })).toBeEnabled();
    });

    it('says when the server is unavailable', async () => {
        confirmPasswordResetAction.mockResolvedValue({ status: 'error', message: 'Try again.' });

        await submit();

        expect(await screen.findByRole('alert')).toHaveTextContent('Try again.');
    });
});

describe('ConfirmPasswordResetPage', () => {
    afterEach(cleanup);

    it('keeps the address out of search engines and the referrer', () => {
        expect(metadata).toMatchObject({ robots: { index: false }, referrer: 'no-referrer' });
    });

    it.each([undefined, '', ['a', 'b']])('shows the invalid state for the token %s', async (token) => {
        render(await ConfirmPasswordResetPage({ searchParams: Promise.resolve({ token }) }));

        expect(screen.getByRole('link', { name: 'Get a new link' })).toBeInTheDocument();
    });
});

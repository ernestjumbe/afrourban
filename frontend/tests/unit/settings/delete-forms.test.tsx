import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

vi.mock('@/app/settings/account/actions', () => ({
    requestAccountDeletionAction: vi.fn(),
    deleteOrganizationAction: vi.fn(),
}));
vi.mock('@/app/account-deletion/cancel/actions', () => ({ cancelAccountDeletionAction: vi.fn() }));
vi.mock('next-auth/react', () => ({ signOut: vi.fn() }));

import { InvalidLink } from '@/app/account-deletion/cancel/_components/cancel-deletion-form';
import { DeleteAccountForm } from '@/app/settings/account/_components/delete-account-form';
import { DeleteOrganizationForm } from '@/app/settings/account/_components/delete-organization-form';
import { DeletionBlockers } from '@/app/settings/account/_components/deletion-blockers';

describe('DeleteAccountForm', () => {
    it('keeps the delete button disabled until the password and DELETE are entered', async () => {
        const user = userEvent.setup();

        render(<DeleteAccountForm graceDays={30} />);

        const button = screen.getByRole('button', { name: 'Delete my account' });
        expect(button).toBeDisabled();
        expect(screen.getByText(/deleted for good in 30 days/)).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Keep my account' })).toHaveAttribute('href', '/');

        await user.type(screen.getByLabelText('Password'), 'secret');
        await user.type(screen.getByLabelText('Type DELETE to confirm'), 'delete');
        expect(button).toBeDisabled();

        await user.clear(screen.getByLabelText('Type DELETE to confirm'));
        await user.type(screen.getByLabelText('Type DELETE to confirm'), 'DELETE');
        expect(button).toBeEnabled();
    });
});

describe('DeleteOrganizationForm', () => {
    const organization = { id: 3, name: 'Alpha Kitchen', event_count: 2, upcoming_event_count: 1 };

    it('opens an inline confirmation, focuses the name field, and unlocks on the matching name', async () => {
        const user = userEvent.setup();

        render(<DeleteOrganizationForm organization={organization} />);

        expect(screen.getByText('2 events · 1 upcoming')).toBeInTheDocument();
        await user.click(screen.getByRole('button', { name: 'Delete organization Alpha Kitchen' }));

        expect(screen.getByText(/deletes Alpha Kitchen and 2 events immediately/)).toBeInTheDocument();
        expect(screen.getByLabelText('Type the organization name')).toHaveFocus();
        const submit = screen.getByRole('button', { name: 'Delete Alpha Kitchen permanently' });
        expect(submit).toHaveTextContent('Delete permanently');
        expect(submit).toBeDisabled();

        await user.type(screen.getByLabelText('Type the organization name'), 'alpha kitchen');
        expect(submit).toBeEnabled();

        await user.click(screen.getByRole('button', { name: 'Keep it' }));
        expect(screen.queryByRole('button', { name: 'Delete Alpha Kitchen permanently' })).not.toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Delete organization Alpha Kitchen' })).toHaveFocus();
    });
});

describe('DeletionBlockers', () => {
    it('offers a way out when only admin blockers apply, and never promises a transfer', () => {
        render(<DeletionBlockers blockers={[{ code: 'admin_managed' }, { code: 'last_superuser' }]} />);

        expect(screen.getByRole('link', { name: 'Back to AfroUrban' })).toHaveAttribute('href', '/');
        expect(screen.queryByText(/hand it to someone else/)).not.toBeInTheDocument();
    });
});

describe('InvalidLink', () => {
    it('offers log in instead of a retry that cannot succeed', () => {
        render(<InvalidLink message="This link is invalid or has expired." />);

        expect(screen.getByRole('link', { name: 'Log in' })).toHaveAttribute('href', '/login');
        expect(screen.queryByRole('button', { name: 'Keep my account' })).not.toBeInTheDocument();
    });
});

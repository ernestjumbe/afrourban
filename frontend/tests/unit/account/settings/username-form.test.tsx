import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('@/app/account/settings/actions', () => ({
    changeUsername: vi.fn(async () => ({
        status: 'success',
        message: 'Username changed to ama_owusu.',
        values: { username: 'ama_owusu' },
    })),
    changePassword: vi.fn(),
}));

import { UsernameForm } from '@/app/account/settings/_components/UsernameForm';

afterEach(() => {
    cleanup();
});

describe('UsernameForm', () => {
    it('shows the session username, then the saved one straight after a change', async () => {
        render(<UsernameForm currentUsername="e2e_owner" />);

        expect(screen.getByText('e2e_owner')).toBeInTheDocument();

        fireEvent.click(screen.getByRole('button', { name: 'Change username' }));

        await waitFor(() => expect(screen.getByText('Username changed to ama_owusu.')).toBeInTheDocument());
        expect(screen.getByText('ama_owusu')).toBeInTheDocument();
        expect(screen.queryByText('e2e_owner')).not.toBeInTheDocument();
    });

    it('says when the session has no username', () => {
        render(<UsernameForm currentUsername="" />);

        expect(screen.getByText('Not set')).toBeInTheDocument();
    });
});

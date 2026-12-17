import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const formStatus = vi.hoisted(() => ({ pending: false }));

vi.mock('react-dom', async (importOriginal) => {
    const actual = await importOriginal<typeof import('react-dom')>();

    return {
        ...actual,
        useFormStatus: () => ({ pending: formStatus.pending, data: null, method: null, action: null }),
    };
});

import { SubmitButton } from '@/components/account';

afterEach(() => {
    cleanup();
});

describe('SubmitButton', () => {
    beforeEach(() => {
        formStatus.pending = false;
    });

    it('renders an enabled submit button when idle', () => {
        render(<SubmitButton>Save profile</SubmitButton>);

        const button = screen.getByRole('button', { name: 'Save profile' });
        expect(button).toHaveAttribute('type', 'submit');
        expect(button).toBeEnabled();
        expect(button).toHaveAttribute('aria-busy', 'false');
    });

    it('disables itself and shows the pending label while submitting', () => {
        formStatus.pending = true;
        render(<SubmitButton pendingLabel="Saving profile…">Save profile</SubmitButton>);

        const button = screen.getByRole('button', { name: 'Saving profile…' });
        expect(button).toBeDisabled();
        expect(button).toHaveAttribute('aria-busy', 'true');
    });
});

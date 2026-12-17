import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('@/app/account/profile/actions', () => ({
    updateProfile: vi.fn(),
    uploadAvatar: vi.fn(),
    removeAvatar: vi.fn(),
}));

import { ProfileForm } from '@/app/account/profile/_components/ProfileForm';

afterEach(() => {
    cleanup();
});

const initialValues = { display_name: 'Ada', bio: 'Hello', phone_number: '', date_of_birth: '1990-05-01' };

describe('ProfileForm', () => {
    it('renders the editable fields with their current values', () => {
        render(<ProfileForm initialValues={initialValues} maxDateOfBirth="2026-12-17" />);

        expect(screen.getByLabelText('Display name')).toHaveValue('Ada');
        expect(screen.getByLabelText('Phone number')).toHaveValue('');
        expect(screen.getByLabelText('Date of birth')).toHaveValue('1990-05-01');
        expect(screen.getByLabelText('Date of birth')).toHaveAttribute('max', '2026-12-17');
        expect(screen.getByRole('button', { name: 'Save profile' })).toHaveAttribute('type', 'submit');
    });

    it('updates the bio counter as the user types', () => {
        render(<ProfileForm initialValues={initialValues} maxDateOfBirth="2026-12-17" />);

        const bio = screen.getByLabelText('Bio');
        expect(screen.getByText('5/500')).toBeInTheDocument();
        expect(bio).toHaveAttribute('aria-describedby', 'bio-hint');

        fireEvent.change(bio, { target: { value: 'Hello there' } });

        expect(screen.getByText('11/500')).toBeInTheDocument();
    });
});

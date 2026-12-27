import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { AccountNav } from '@/app/account/_components/AccountNav';
import { isActiveSection } from '@/app/account/_lib/sections';

describe('account navigation', () => {
    it('marks the section containing the current path as current', () => {
        render(<AccountNav pathname="/account/organizations/4/edit" />);

        expect(screen.getByRole('link', { name: 'Organizations' })).toHaveAttribute('aria-current', 'page');
        expect(screen.getByRole('link', { name: 'Profile' })).not.toHaveAttribute('aria-current');
    });

    it('has bookmarked events after privacy, also for staff', () => {
        const labels = () => screen.getAllByRole('link').map((link) => link.textContent);
        const { unmount } = render(<AccountNav pathname="/account/events" />);

        expect(labels()).toEqual(['Profile', 'Followers', 'Privacy', 'Saved events', 'Organizations', 'Settings']);
        expect(screen.getByRole('link', { name: 'Saved events' })).toHaveAttribute('aria-current', 'page');
        unmount();

        render(<AccountNav pathname="/account/events" isStaff />);
        expect(labels()).toEqual(['Profile', 'Saved events', 'Organizations', 'Settings']);
    });

    it('does not treat a shared prefix as the same section', () => {
        expect(isActiveSection('/account/profiles', '/account/profile')).toBe(false);
        expect(isActiveSection('/account/profile', '/account/profile')).toBe(true);
    });
});

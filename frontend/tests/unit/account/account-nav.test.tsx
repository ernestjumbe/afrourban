import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { AccountNav } from '@/app/account/_components/AccountNav';
import { isActiveSection } from '@/app/account/_lib/sections';

const at = vi.hoisted(() => ({ pathname: '/account' }));

vi.mock('next/navigation', () => ({ usePathname: () => at.pathname }));

function open(pathname: string, isStaff = false) {
    at.pathname = pathname;

    return render(<AccountNav isStaff={isStaff} />);
}

describe('account navigation', () => {
    it('marks the section containing the current path as current', () => {
        open('/account/brand-spaces/4/edit');

        expect(screen.getByRole('link', { name: 'Your Brand Spaces' })).toHaveAttribute('aria-current', 'page');
        expect(screen.getByRole('link', { name: 'Profile' })).not.toHaveAttribute('aria-current');
    });

    it('has saved quizzes, saved events and hosted events after privacy, also for staff', () => {
        const labels = () => screen.getAllByRole('link').map((link) => link.textContent);
        const { unmount } = open('/account/events');

        expect(labels()).toEqual(['Profile', 'Followers', 'Privacy', 'Saved quizzes', 'Saved events', 'Hosting', 'Your Brand Spaces', 'Settings']);
        expect(screen.getByRole('link', { name: 'Saved events' })).toHaveAttribute('aria-current', 'page');
        unmount();

        open('/account/events', true);
        expect(labels()).toEqual(['Profile', 'Saved quizzes', 'Saved events', 'Hosting', 'Your Brand Spaces', 'Settings']);
    });

    it('brings the current link to the middle of the row, also after going to another page', () => {
        // jsdom has no layout: every link is 100 wide in a row that shows 300.
        const width = vi.spyOn(HTMLElement.prototype, 'offsetWidth', 'get').mockReturnValue(100);
        const row = vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(300);
        const left = vi.spyOn(HTMLElement.prototype, 'offsetLeft', 'get').mockImplementation(function (this: HTMLElement) {
            return [...document.querySelectorAll('a')].indexOf(this as HTMLAnchorElement) * 100;
        });
        const { rerender } = open('/account/hosting');

        expect(screen.getByRole('list').scrollLeft).toBe(400);

        at.pathname = '/account/settings';
        rerender(<AccountNav />);
        expect(screen.getByRole('list').scrollLeft).toBe(600);
        expect(screen.getByRole('link', { name: 'Settings' })).toHaveAttribute('aria-current', 'page');

        [width, row, left].forEach((spy) => spy.mockRestore());
    });

    it('does not treat a shared prefix as the same section', () => {
        expect(isActiveSection('/account/profiles', '/account/profile')).toBe(false);
        expect(isActiveSection('/account/profile', '/account/profile')).toBe(true);
    });
});

import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('next/link', () => ({
    default: ({ children, href, ...props }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) => (
        <a href={href} {...props}>
            {children}
        </a>
    ),
}));

vi.mock('next/navigation', () => ({
    usePathname: () => '/events/12',
}));

import { SiteNavigation } from '@/components/site-navigation';
import { getVisibleNavigationItems, siteShell } from '@/lib/site-config';

describe('SiteNavigation', () => {
    afterEach(cleanup);

    it('renders only the main menu items and exposes a menu trigger', () => {
        render(
            <SiteNavigation
                items={getVisibleNavigationItems()}
                wordmark={siteShell.wordmark}
                theme="dark"
                onToggleTheme={vi.fn()}
            />,
        );

        const brandLink = screen.getByRole('link', { name: 'AfroUrban' });

        expect(brandLink.getAttribute('href')).toBe('/');
        const businessLinks = screen.getAllByRole('link', { name: /brand spaces/i });
        const quizLinks = screen.getAllByRole('link', { name: /quizzes/i });
        const eventLinks = screen.getAllByRole('link', { name: /events/i });

        expect(businessLinks).toHaveLength(2);
        expect(businessLinks.every((link) => link.getAttribute('href') === '/brand-spaces')).toBe(true);
        expect(quizLinks).toHaveLength(2);
        expect(eventLinks).toHaveLength(2);
        expect(screen.getAllByRole('button', { name: 'Switch to light theme' })).toHaveLength(1);
        expect(screen.getAllByRole('button', { name: 'Open search' })).toHaveLength(1);
        expect(eventLinks.every((link) => link.getAttribute('aria-current') === 'page')).toBe(true);
        expect(quizLinks.some((link) => link.hasAttribute('aria-current'))).toBe(false);
        expect(screen.getAllByRole('link', { name: /log in/i })).toHaveLength(2);
        expect(screen.getByRole('button', { name: 'Open navigation menu' })).not.toBeNull();
    });

    it('replaces the login links with log out buttons for a signed-in visitor', async () => {
        const onSignOut = vi.fn();

        render(
            <SiteNavigation
                items={getVisibleNavigationItems()}
                wordmark={siteShell.wordmark}
                theme="dark"
                onToggleTheme={vi.fn()}
                isAuthenticated
                onSignOut={onSignOut}
            />,
        );

        const logoutButtons = screen.getAllByRole('button', { name: /log out/i });

        expect(screen.queryAllByRole('link', { name: /log in/i })).toHaveLength(0);
        expect(logoutButtons).toHaveLength(2);

        logoutButtons[0].click();

        expect(onSignOut).toHaveBeenCalledTimes(1);
    });

    it('links signed-in visitors to their account and hides it from guests', () => {
        const { rerender } = render(
            <SiteNavigation
                items={getVisibleNavigationItems()}
                wordmark={siteShell.wordmark}
                theme="dark"
                onToggleTheme={vi.fn()}
                isAuthenticated
            />,
        );

        const accountLinks = screen.getAllByRole('link', { name: /^account$/i });

        expect(accountLinks).toHaveLength(2);
        accountLinks.forEach((link) => expect(link).toHaveAttribute('href', '/account'));

        rerender(
            <SiteNavigation
                items={getVisibleNavigationItems()}
                wordmark={siteShell.wordmark}
                theme="dark"
                onToggleTheme={vi.fn()}
            />,
        );

        expect(screen.queryAllByRole('link', { name: /^account$/i })).toHaveLength(0);
    });
});

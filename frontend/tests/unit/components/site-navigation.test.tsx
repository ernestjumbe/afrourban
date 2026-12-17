import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('next/link', () => ({
    default: ({ children, href, ...props }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) => (
        <a href={href} {...props}>
            {children}
        </a>
    ),
}));

vi.mock('next/image', () => ({
    default: ({ alt, priority: _priority, ...props }: React.ImgHTMLAttributes<HTMLImageElement> & { priority?: boolean }) => (
        // eslint-disable-next-line @next/next/no-img-element
        <img alt={alt} {...props} />
    ),
}));

import { SiteNavigation } from '@/components/site-navigation';
import { getThemeTokens, getVisibleNavigationItems, siteShell } from '@/lib/site-config';

describe('SiteNavigation', () => {
    afterEach(cleanup);

    it('renders only the launch navigation items and exposes a menu trigger', () => {
        render(
            <SiteNavigation
                items={getVisibleNavigationItems()}
                wordmark={siteShell.wordmark}
                isDark
                tokens={getThemeTokens(true)}
                onToggleTheme={vi.fn()}
            />,
        );

        const brandLink = screen.getByRole('link', { name: 'AfroUrban' });

        expect(brandLink.getAttribute('href')).toBe('/');
        const businessLinks = screen.getAllByRole('link', { name: /businesses/i });
        const storyLinks = screen.getAllByRole('link', { name: /stories/i });
        const eventLinks = screen.getAllByRole('link', { name: /events/i });

        expect(businessLinks).toHaveLength(2);
        expect(businessLinks.every((link) => link.getAttribute('href') === '/businesses')).toBe(true);
        expect(storyLinks).toHaveLength(2);
        expect(eventLinks).toHaveLength(2);
        expect(screen.getAllByRole('button', { name: 'Switch to light theme' })).toHaveLength(1);
        expect(screen.getAllByRole('button', { name: 'Open search' })).toHaveLength(2);
        expect(screen.getAllByRole('link', { name: /login/i })).toHaveLength(2);
        expect(screen.getByRole('button', { name: 'Open navigation menu' })).not.toBeNull();
    });

    it('replaces the login links with logout buttons for a signed-in visitor', async () => {
        const onSignOut = vi.fn();

        render(
            <SiteNavigation
                items={getVisibleNavigationItems()}
                wordmark={siteShell.wordmark}
                isDark
                tokens={getThemeTokens(true)}
                onToggleTheme={vi.fn()}
                isAuthenticated
                onSignOut={onSignOut}
            />,
        );

        const logoutButtons = screen.getAllByRole('button', { name: /logout/i });

        expect(screen.queryAllByRole('link', { name: /login/i })).toHaveLength(0);
        expect(logoutButtons).toHaveLength(2);

        logoutButtons[0].click();

        expect(onSignOut).toHaveBeenCalledTimes(1);
    });

    it('links signed-in visitors to their account and hides it from guests', () => {
        const { rerender } = render(
            <SiteNavigation
                items={getVisibleNavigationItems()}
                wordmark={siteShell.wordmark}
                isDark
                tokens={getThemeTokens(true)}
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
                isDark
                tokens={getThemeTokens(true)}
                onToggleTheme={vi.fn()}
            />,
        );

        expect(screen.queryAllByRole('link', { name: /^account$/i })).toHaveLength(0);
    });
});
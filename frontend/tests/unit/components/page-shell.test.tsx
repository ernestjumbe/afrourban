import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('next/link', () => ({
    default: ({ children, href, ...props }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) => (
        <a href={href} {...props}>
            {children}
        </a>
    ),
}));

vi.mock('next/navigation', () => ({
    usePathname: () => '/',
}));

vi.mock('next-auth/react', () => ({
    useSession: () => ({ data: null, status: 'unauthenticated' }),
    signOut: vi.fn(),
}));

import { PageShell } from '@/components/page-shell';

describe('PageShell', () => {
    afterEach(() => {
        cleanup();
        localStorage.clear();
        document.documentElement.removeAttribute('data-theme');
    });

    it('renders the header and footer and wraps page content in the main landmark', () => {
        render(
            <PageShell>
                <section>
                    <h1>Launch Edition</h1>
                </section>
            </PageShell>,
        );

        const main = screen.getByRole('main');
        const homeLinks = screen.getAllByRole('link', { name: 'AfroUrban' });

        expect(screen.getByRole('banner')).not.toBeNull();
        expect(screen.getByRole('contentinfo')).not.toBeNull();
        expect(homeLinks.some((link) => link.getAttribute('href') === '/')).toBe(true);
        expect(within(main).getByRole('heading', { level: 1, name: 'Launch Edition' })).not.toBeNull();
    });

    it('shows the release id in the footer, defaulting to dev', () => {
        const defaultShell = render(<PageShell>content</PageShell>);

        expect(within(defaultShell.container).getByTestId('release-id').textContent).toBe('Release dev');

        const releasedShell = render(<PageShell releaseId="sha-abc123">content</PageShell>);

        expect(within(releasedShell.container).getByTestId('release-id').textContent).toBe('Release sha-abc123');
    });

    it('credits the source of the place names', () => {
        render(<PageShell>content</PageShell>);

        const footer = within(screen.getByRole('contentinfo'));

        expect(footer.getByRole('link', { name: /OpenStreetMap contributors/ })).toHaveAttribute('href', 'https://www.openstreetmap.org/copyright');
        expect(footer.getByRole('link', { name: 'GeoNames' })).toHaveAttribute('href', 'https://www.geonames.org/');
        expect(footer.getByRole('link', { name: 'CC BY 4.0' })).toHaveAttribute('href', 'https://creativecommons.org/licenses/by/4.0/');
    });

    it('links to our profiles on social media', () => {
        render(<PageShell>content</PageShell>);

        const social = within(screen.getByRole('contentinfo')).getByRole('navigation', { name: 'Social media' });

        expect(within(social).getAllByRole('link').map((link) => [link.textContent, link.getAttribute('href')])).toEqual([
            ['Instagram', 'https://www.instagram.com/afrourbandk'],
            ['TikTok', 'https://www.tiktok.com/@afrourban'],
            ['Facebook', 'https://www.facebook.com/afrourbandk'],
            ['YouTube', 'https://www.youtube.com/@afrourban6151'],
            ['X', 'https://x.com/afrourbanco'],
        ]);
    });

    it('has no links that go nowhere', () => {
        render(<PageShell>content</PageShell>);

        expect(screen.getAllByRole('link').filter((link) => link.getAttribute('href') === '#')).toHaveLength(0);
    });

    it('switches between night and day and remembers the choice', async () => {
        const user = userEvent.setup();

        render(<PageShell>content</PageShell>);

        await user.click(screen.getByRole('button', { name: 'Switch to light theme' }));

        expect(document.documentElement.dataset.theme).toBe('light');
        expect(localStorage.getItem('afrourban-theme')).toBe('light');

        await user.click(screen.getByRole('button', { name: 'Switch to dark theme' }));

        expect(document.documentElement.dataset.theme).toBe('dark');
        expect(localStorage.getItem('afrourban-theme')).toBe('dark');
    });
});

import { render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

vi.mock('next/link', () => ({
    default: ({ children, href, ...props }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) => (
        <a href={href} {...props}>
            {children}
        </a>
    ),
}));

vi.mock('next-auth/react', () => ({
    useSession: () => ({ data: null, status: 'unauthenticated' }),
    signOut: vi.fn(),
}));

import { PageShell } from '@/components/page-shell';

describe('PageShell', () => {
    it('renders the editorial frame and wraps page content in the main landmark', () => {
        render(
            <PageShell>
                <section>
                    <h1>Launch Edition</h1>
                </section>
            </PageShell>,
        );

        const main = screen.getByRole('main');
        const homeLinks = screen.getAllByRole('link', { name: 'AfroUrban' });

        expect(screen.getByTestId('page-shell-trim')).not.toBeNull();
        expect(homeLinks.some((link) => link.getAttribute('href') === '/')).toBe(true);
        expect(within(main).getByRole('heading', { level: 1, name: 'Launch Edition' })).not.toBeNull();
    });

    it('shows the release id in the footer, defaulting to dev', () => {
        const defaultShell = render(<PageShell>content</PageShell>);

        expect(within(defaultShell.container).getByTestId('release-id').textContent).toBe('Release dev');

        const releasedShell = render(<PageShell releaseId="sha-abc123">content</PageShell>);

        expect(within(releasedShell.container).getByTestId('release-id').textContent).toBe('Release sha-abc123');
    });
});
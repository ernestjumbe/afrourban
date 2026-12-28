import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';

import { IdentityHeader } from '@/components/account';

afterEach(() => {
    cleanup();
});

describe('IdentityHeader', () => {
    it('renders the title, caption, and action slot', () => {
        render(
            <IdentityHeader title="Lagos Sound Collective" caption="Nonprofit" imageShape="square">
                <a href="/organizations/lagos">View public page</a>
            </IdentityHeader>,
        );

        expect(screen.getByRole('heading', { level: 2, name: 'Lagos Sound Collective' })).toBeInTheDocument();
        expect(screen.getByText('Nonprofit')).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'View public page' })).toBeInTheDocument();
    });

    it('has no empty cover for a person, who never gets one', () => {
        render(<IdentityHeader title="Ada Okafor" />);

        expect(screen.queryByTestId('identity-header-cover-placeholder')).toBeNull();
    });

    it('falls back to initials and a placeholder cover without images', () => {
        render(<IdentityHeader title="Ada Okafor" imageShape="square" />);

        expect(screen.getByTestId('identity-header-initials')).toHaveTextContent('AO');
        expect(screen.getByTestId('identity-header-cover-placeholder')).toBeInTheDocument();
        expect(screen.queryByRole('img')).not.toBeInTheDocument();
    });

    it('prefers explicit initials', () => {
        render(<IdentityHeader title="Ada Okafor" initials="AD" />);

        expect(screen.getByTestId('identity-header-initials')).toHaveTextContent('AD');
    });

    it('renders the cover and identity image when provided', () => {
        const { container } = render(
            <IdentityHeader
                title="Ada Okafor"
                coverUrl="https://media.example.test/cover.jpg"
                imageUrl="https://media.example.test/avatar.jpg"
            />,
        );

        expect(screen.getByRole('img', { name: 'Ada Okafor avatar' })).toHaveAttribute('src', 'https://media.example.test/avatar.jpg');
        expect(container.querySelector('img[src="https://media.example.test/cover.jpg"]')).not.toBeNull();
        expect(screen.queryByTestId('identity-header-initials')).not.toBeInTheDocument();
    });

    it('offers the small cover to small screens', () => {
        const { container } = render(<IdentityHeader title="Kente Cuts" imageShape="square" coverUrl="/large.webp" coverSmallUrl="/small.webp" />);

        expect(container.querySelector('img')).toHaveAttribute('srcset', '/small.webp 960w, /large.webp 1920w');
    });
});

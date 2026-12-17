import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';

import { AccountSection, FieldError, FormMessage } from '@/components/account';

afterEach(() => {
    cleanup();
});

describe('FieldError', () => {
    it('renders nothing without messages', () => {
        const { container: empty } = render(<FieldError id="e1" messages={[]} />);
        const { container: missing } = render(<FieldError id="e2" />);

        expect(empty).toBeEmptyDOMElement();
        expect(missing).toBeEmptyDOMElement();
    });

    it('renders every message under the given id without an alert role', () => {
        render(<FieldError id="bio-error" messages={['Too long.', 'Contains a link.']} />);

        const node = screen.getByText('Too long.').parentElement;
        expect(node).toHaveAttribute('id', 'bio-error');
        expect(screen.getByText('Contains a link.')).toBeInTheDocument();
        expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    });
});

describe('FormMessage', () => {
    it('renders nothing when idle or without a message', () => {
        const { container: idle } = render(<FormMessage status="idle" message="Ignored" />);
        const { container: blank } = render(<FormMessage status="success" />);

        expect(idle).toBeEmptyDOMElement();
        expect(blank).toBeEmptyDOMElement();
    });

    it('announces success politely', () => {
        render(<FormMessage status="success" message="Profile saved." />);

        expect(screen.getByRole('status')).toHaveTextContent('Profile saved.');
        expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    });

    it('announces errors as alerts', () => {
        render(<FormMessage status="error" message="Something went wrong." />);

        expect(screen.getByRole('alert')).toHaveTextContent('Something went wrong.');
    });
});

describe('AccountSection', () => {
    it('labels the section with its serif heading', () => {
        render(
            <AccountSection title="Basics" description="How you appear to others.">
                <p>Fields</p>
            </AccountSection>,
        );

        expect(screen.getByRole('region', { name: 'Basics' })).toHaveTextContent('How you appear to others.');
        expect(screen.getByRole('heading', { level: 2, name: 'Basics' })).toBeInTheDocument();
    });
});

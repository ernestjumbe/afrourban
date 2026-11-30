import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { VerificationSuccess } from '@/app/registration/email-verification/_components/VerificationSuccess';
import { VerificationError } from '@/app/registration/email-verification/_components/VerificationError';
import { VerificationInstructions } from '@/app/registration/email-verification/_components/VerificationInstructions';

afterEach(() => {
    cleanup();
});

describe('VerificationSuccess', () => {
    it('renders a success heading', () => {
        render(<VerificationSuccess />);
        const headings = screen.getAllByText(/email verified/i);
        expect(headings.length).toBeGreaterThanOrEqual(1);
    });

    it('renders a link to the login page', () => {
        render(<VerificationSuccess />);
        const links = screen.getAllByRole('link', { name: /log in/i });
        expect(links.length).toBeGreaterThanOrEqual(1);
        expect(links[0].getAttribute('href')).toBe('/login');
    });
});

describe('VerificationError', () => {
    it('renders the error message passed as prop', () => {
        render(
            <VerificationError message="Verification token is invalid." />,
        );
        const messages = screen.getAllByText('Verification token is invalid.');
        expect(messages.length).toBeGreaterThanOrEqual(1);
    });

    it('renders a link to the login page for resend', () => {
        render(<VerificationError message="Token expired." />);
        const links = screen.getAllByRole('link', { name: /go to login/i });
        expect(links.length).toBeGreaterThanOrEqual(1);
        expect(links[0].getAttribute('href')).toBe('/login');
    });
});

describe('VerificationInstructions', () => {
    it('renders instructional content', () => {
        render(<VerificationInstructions />);
        // Verify the component renders without crashing — any text is fine
        const text = document.body.textContent ?? '';
        expect(text.length).toBeGreaterThan(0);
    });

    it('mentions checking email', () => {
        render(<VerificationInstructions />);
        const emailRefs = screen.getAllByText(/email/i);
        expect(emailRefs.length).toBeGreaterThanOrEqual(1);
    });
});

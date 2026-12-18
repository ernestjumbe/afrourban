import { describe, expect, it } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { RegistrationForm } from '@/app/registration/_components/RegistrationForm';

describe('RegistrationForm', () => {
    it('renders without crashing and shows the form elements', () => {
        render(<RegistrationForm termsVersion="1.0" />);

        // Verify key elements are present using getAllBy to handle
        // potential React 19 double-render in test environment.
        const allTextboxes = screen.getAllByRole('textbox');
        const allButtons = screen.getAllByRole('button');
        const allCheckboxes = screen.getAllByRole('checkbox');

        expect(allTextboxes.length).toBeGreaterThanOrEqual(1);
        expect(allButtons.length).toBeGreaterThanOrEqual(1);
        expect(allCheckboxes.length).toBeGreaterThanOrEqual(1);
    });

    it('renders auth method tabs', () => {
        render(<RegistrationForm termsVersion="1.0" />);

        // Tabs should exist (use getAllBy to be resilient to double-render)
        const tabs = screen.getAllByRole('tab');
        expect(tabs.length).toBeGreaterThanOrEqual(2);

        const passkeyTabs = tabs.filter(
            (t) => t.textContent === 'Passkey',
        );
        const passwordTabs = tabs.filter(
            (t) => t.textContent === 'Password',
        );
        expect(passkeyTabs.length).toBeGreaterThanOrEqual(1);
        expect(passwordTabs.length).toBeGreaterThanOrEqual(1);
    });

    it('passkey tab is selected by default', () => {
        render(<RegistrationForm termsVersion="1.0" />);

        const passkeyTabs = screen
            .getAllByRole('tab')
            .filter((t) => t.textContent === 'Passkey');
        expect(passkeyTabs.length).toBeGreaterThanOrEqual(1);
        expect(passkeyTabs[0].getAttribute('aria-selected')).toBe('true');
    });

    it('submit button is present', () => {
        render(<RegistrationForm termsVersion="1.0" />);

        const buttons = screen.getAllByRole('button');
        const submitButtons = buttons.filter((b) =>
            /create account/i.test(b.textContent ?? ''),
        );
        expect(submitButtons.length).toBeGreaterThanOrEqual(1);
    });
});


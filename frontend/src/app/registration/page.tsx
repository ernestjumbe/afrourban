import type { Metadata } from 'next';

import { RegistrationForm } from './_components/RegistrationForm';
import { RegistrationIntro } from './_components/RegistrationIntro';

export const metadata: Metadata = {
    title: 'Create your account',
    description:
        'Join AfroUrban to follow stories, RSVP to events, and pitch your work. Free, takes a minute.',
};

/**
 * Registration page — `/registration`
 *
 * Renders the Auth Page recipe from `guide/RECIPES.md` (Section 3):
 * - Gold trim + sticky nav (handled by PageShell in the root layout)
 * - Split-panel layout: editorial intro (left) + registration form (right)
 * - Serif narrative heading, uppercase tracked sans labels
 * - Dark-first canvas with gold primary CTA
 *
 * The PageShell wrapper is provided by the root layout. This page
 * only renders the content grid.
 */
export default function RegistrationPage() {
    return (
        <div className="registration-page">
            <RegistrationIntro />
            <RegistrationForm />
        </div>
    );
}

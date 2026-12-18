import type { Metadata } from 'next';

import { fetchLegalPage } from '@/app/legal/_lib/fetch-legal-page';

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
 *
 * Re-rendered at most every five minutes (the legal page fetch revalidates),
 * so a newly published Terms version reaches the form quickly.
 */
export default async function RegistrationPage() {
    // The Terms version shown here is sent with the registration, so Django
    // records exactly which version the user agreed to. Null while none is published.
    const terms = await fetchLegalPage('terms');

    return (
        <div className="registration-page">
            <RegistrationIntro />
            <RegistrationForm termsVersion={terms?.version ?? null} />
        </div>
    );
}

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
 * Sign-up page (recipe in `guide/RECIPES.md`): what an account gives you on
 * the left, the form on the right. The page shell comes from the root layout.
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

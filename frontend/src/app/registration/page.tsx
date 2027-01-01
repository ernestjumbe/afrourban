import { fetchLegalPage } from '@/app/legal/_lib/fetch-legal-page';
import { parseId } from '@/lib/parse-id';
import { pageMetadata } from '@/lib/share/metadata';

import { RegistrationForm } from './_components/RegistrationForm';
import { RegistrationIntro } from './_components/RegistrationIntro';

export const metadata = pageMetadata('registration');

// Render on every request. The image is built without Django, so a prerendered page
// has no Terms version and Django refuses every registration sent from it. The Terms
// themselves are still cached for five minutes (`fetchLegalPage`).
export const dynamic = 'force-dynamic';

type RegistrationPageProps = {
    searchParams: Promise<{ question?: string | string[] }>;
};

/**
 * Registration page — `/registration`
 *
 * Sign-up page (recipe in `guide/RECIPES.md`): what an account gives you on
 * the left, the form on the right. The page shell comes from the root layout.
 */
export default async function RegistrationPage({ searchParams }: RegistrationPageProps) {
    // Set by the links beside the question of the day, to count new accounts.
    const question = parseId((await searchParams).question);
    // The Terms version shown here is sent with the registration, so Django
    // records exactly which version the user agreed to. Null while none is published.
    const terms = await fetchLegalPage('terms');

    return (
        <div className="registration-page">
            <RegistrationIntro />
            <RegistrationForm termsVersion={terms?.version ?? null} questionId={question} />
        </div>
    );
}

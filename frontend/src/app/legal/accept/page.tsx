import type { Metadata } from 'next';
import Link from 'next/link';
import { redirect } from 'next/navigation';

import { auth } from '@/auth';
import { getSafeRedirectPath } from '@/app/login/_lib/redirect';

import { fetchLegalPage } from '../_lib/fetch-legal-page';
import { formatLegalDate } from '../_lib/format';
import { AcceptForm } from './_components/AcceptForm';

export const metadata: Metadata = {
    title: 'Updated Terms of Service',
    robots: { index: false },
};

// Depends on the session, so never cache.
export const dynamic = 'force-dynamic';

type AcceptPageProps = {
    searchParams: Promise<{ callbackUrl?: string | string[]; outdated?: string }>;
};

/**
 * Re-accept page — `/legal/accept`.
 *
 * The proxy sends signed-in users here while `session.termsNeedsAcceptance`
 * is true. Accepting records the acceptance in Django and returns the user to
 * `callbackUrl` (same-site paths only).
 */
export default async function TermsAcceptPage({ searchParams }: AcceptPageProps) {
    const params = await searchParams;
    const callbackUrl = getSafeRedirectPath(params.callbackUrl);
    const session = await auth();

    if (!session?.user) {
        redirect(`/login?callbackUrl=${encodeURIComponent('/legal/accept')}`);
    }

    if (!session.termsNeedsAcceptance) {
        redirect(callbackUrl);
    }

    const terms = await fetchLegalPage('terms');

    return (
        <section className="legal-accept">
            <p className="legal-accept__eyebrow">Legal</p>
            <h1 className="legal-accept__title">Our Terms of Service have changed.</h1>

            {params.outdated && (
                <p className="legal-accept__error" role="status">
                    The terms were updated again while you were reading. This is the latest version.
                </p>
            )}

            {terms ? (
                <>
                    <p className="legal-accept__body">
                        Please review version {terms.version}, effective {formatLegalDate(terms.effective_date)}, before you
                        continue. You can read the{' '}
                        <Link href="/legal/terms" target="_blank" rel="noopener">
                            full Terms of Service
                        </Link>{' '}
                        in a new tab.
                    </p>
                    {terms.summary_of_changes && (
                        <div className="legal-accept__summary">
                            <p className="legal-page__rail-title">What changed</p>
                            <p>{terms.summary_of_changes}</p>
                        </div>
                    )}
                    <AcceptForm version={terms.version} callbackUrl={callbackUrl} />
                </>
            ) : (
                <p className="legal-accept__body" role="alert">
                    We could not load the Terms of Service right now. Please try again in a moment.
                </p>
            )}
        </section>
    );
}

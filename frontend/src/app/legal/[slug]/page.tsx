import type { Metadata } from 'next';
import { notFound } from 'next/navigation';

import { LegalDocument } from '../_components/LegalDocument';
import { fetchLegalPage } from '../_lib/fetch-legal-page';
import { LEGAL_LINKS, toDocumentType } from '../_lib/slugs';

/** Re-fetch legal content from Django at most every five minutes (ISR). */
export const revalidate = 300;

type LegalPageProps = {
    params: Promise<{ slug: string }>;
};

export function generateStaticParams() {
    return LEGAL_LINKS.map((link) => ({ slug: link.slug }));
}

export async function generateMetadata({ params }: LegalPageProps): Promise<Metadata> {
    const { slug } = await params;
    const link = LEGAL_LINKS.find((item) => item.slug === slug);

    return link ? { title: link.label, description: `AfroUrban ${link.label}.` } : {};
}

/**
 * Legal page — `/legal/terms`, `/legal/privacy`, `/legal/cookies`.
 *
 * Content is edited in the Wagtail CMS and fetched server-side from
 * `GET /api/v1/legal/pages/<document_type>/`.
 */
export default async function LegalSlugPage({ params }: LegalPageProps) {
    const { slug } = await params;
    const documentType = toDocumentType(slug);

    if (!documentType) {
        notFound();
    }

    const page = await fetchLegalPage(documentType);

    if (!page) {
        notFound();
    }

    return <LegalDocument page={page} />;
}

import type { Metadata } from 'next';
import { notFound } from 'next/navigation';

import { pageMetadata } from '@/lib/share/metadata';

import { LegalDocument } from '../_components/LegalDocument';
import { fetchLegalPage } from '../_lib/fetch-legal-page';
import { isLegalSlug, LEGAL_LINKS, toDocumentType } from '../_lib/slugs';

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

    return pageMetadata(isLegalSlug(slug) ? slug : 'not-found');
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

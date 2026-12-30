import type { Metadata } from 'next';
import { notFound } from 'next/navigation';

import { pageMetadata } from '@/lib/share/metadata';

import { LegalDocument } from '../_components/LegalDocument';
import { fetchLegalPage } from '../_lib/fetch-legal-page';
import { isLegalSlug, toDocumentType } from '../_lib/slugs';

// Render on every request. The image is built without Django, so prerendered pages would answer
// 404 after every release. The text itself is still cached for five minutes (`fetchLegalPage`).
export const dynamic = 'force-dynamic';

type LegalPageProps = {
    params: Promise<{ slug: string }>;
};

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

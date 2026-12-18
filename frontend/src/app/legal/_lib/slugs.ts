import { legalNavigation } from '@/lib/site-config';

/** Public URL slugs for legal pages, mapped to the Django `document_type`. */
export const LEGAL_SLUGS = {
    terms: 'terms',
    privacy: 'privacy',
    cookies: 'cookies',
} as const;

export type LegalSlug = keyof typeof LEGAL_SLUGS;
export type LegalDocumentType = (typeof LEGAL_SLUGS)[LegalSlug];

export const LEGAL_LINKS: ReadonlyArray<{ slug: LegalSlug; label: string; href: string }> = legalNavigation;

export function isLegalSlug(value: string): value is LegalSlug {
    return Object.prototype.hasOwnProperty.call(LEGAL_SLUGS, value);
}

export function toDocumentType(slug: string): LegalDocumentType | null {
    return isLegalSlug(slug) ? LEGAL_SLUGS[slug] : null;
}

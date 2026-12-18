import { describe, expect, it } from 'vitest';

import { formatLegalDate } from '@/app/legal/_lib/format';
import { sanitizeLegalHtml } from '@/app/legal/_lib/sanitize';
import { LegalPageSchema } from '@/app/legal/_lib/schemas';
import { isLegalSlug, LEGAL_LINKS, toDocumentType } from '@/app/legal/_lib/slugs';

const validPage = {
    title: 'Terms of Service',
    document_type: 'terms',
    version: '1.2',
    effective_date: '2026-12-01',
    summary_of_changes: 'Clarified data retention.',
    last_published_at: '2026-12-01T09:00:00Z',
    body: [
        { type: 'heading', id: 'a', value: 'Introduction' },
        { type: 'paragraph', id: 'b', value: '<p>Hello</p>' },
        { type: 'section', id: 'c', value: { anchor: 'your-data', title: 'Your data', body: '<p>Kept safe.</p>' } },
    ],
};

describe('LegalPageSchema', () => {
    it('accepts a valid page', () => {
        expect(LegalPageSchema.safeParse(validPage).success).toBe(true);
    });

    it('rejects an unknown block type', () => {
        const page = { ...validPage, body: [{ type: 'image', id: 'x', value: 'y' }] };

        expect(LegalPageSchema.safeParse(page).success).toBe(false);
    });

    it('rejects an unsafe section anchor', () => {
        const page = {
            ...validPage,
            body: [{ type: 'section', id: 'c', value: { anchor: 'x" onclick="y', title: 't', body: '' } }],
        };

        expect(LegalPageSchema.safeParse(page).success).toBe(false);
    });

    it('rejects an unknown document type', () => {
        expect(LegalPageSchema.safeParse({ ...validPage, document_type: 'refunds' }).success).toBe(false);
    });
});

describe('legal slugs', () => {
    it('maps the three public slugs', () => {
        expect(LEGAL_LINKS.map((link) => link.slug)).toEqual(['terms', 'privacy', 'cookies']);
        expect(toDocumentType('privacy')).toBe('privacy');
    });

    it('rejects other slugs, including prototype keys', () => {
        expect(toDocumentType('refunds')).toBeNull();
        expect(isLegalSlug('toString')).toBe(false);
    });
});

describe('sanitizeLegalHtml', () => {
    it('keeps the allowed markup', () => {
        expect(sanitizeLegalHtml('<p><b>Bold</b> and <a href="/legal/privacy">link</a></p>')).toBe(
            '<p><b>Bold</b> and <a href="/legal/privacy">link</a></p>',
        );
    });

    it('strips scripts, handlers and javascript: links', () => {
        const html = sanitizeLegalHtml('<p onclick="x()">Hi<script>alert(1)</script><a href="javascript:alert(1)">x</a></p>');

        expect(html).not.toContain('script');
        expect(html).not.toContain('onclick');
        expect(html).not.toContain('javascript:');
    });

    it('opens external links safely in a new tab', () => {
        expect(sanitizeLegalHtml('<a href="https://example.com">x</a>')).toBe(
            '<a href="https://example.com" rel="noopener noreferrer" target="_blank">x</a>',
        );
    });
});

describe('formatLegalDate', () => {
    it('formats an ISO date without time zone drift', () => {
        expect(formatLegalDate('2026-12-01')).toBe('1 Dec 2026');
    });
});

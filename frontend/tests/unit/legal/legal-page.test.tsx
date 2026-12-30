import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import * as legalPage from '@/app/legal/[slug]/page';
import { fetchLegalPage } from '@/app/legal/_lib/fetch-legal-page';

vi.mock('@/app/legal/_lib/fetch-legal-page', () => ({ fetchLegalPage: vi.fn() }));

const fetchLegalPageMock = vi.mocked(fetchLegalPage);
const open = (slug: string) => legalPage.default({ params: Promise.resolve({ slug }) });

describe('legal pages', () => {
    beforeEach(() => {
        fetchLegalPageMock.mockReset();
    });

    it('are never prerendered, because the image is built without Django', () => {
        expect(legalPage.dynamic).toBe('force-dynamic');
        expect(legalPage).not.toHaveProperty('generateStaticParams');
    });

    it('show the published text', async () => {
        fetchLegalPageMock.mockResolvedValue({
            title: 'Cookie Policy',
            document_type: 'cookies',
            version: '1.0',
            effective_date: '2026-12-30',
            summary_of_changes: '',
            last_published_at: null,
            body: [],
        });
        render(await open('cookies'));

        expect(fetchLegalPageMock).toHaveBeenCalledWith('cookies');
        expect(screen.getByRole('heading', { level: 1, name: 'Cookie Policy' })).toBeInTheDocument();
    });

    it.each(['cookies', 'refunds'])('answer 404 when nothing is published at %s', async (slug) => {
        fetchLegalPageMock.mockResolvedValue(null);

        await expect(open(slug)).rejects.toThrow('NEXT_HTTP_ERROR_FALLBACK;404');
    });
});

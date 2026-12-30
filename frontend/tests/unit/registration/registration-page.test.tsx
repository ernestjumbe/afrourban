import { render } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { fetchLegalPage } from '@/app/legal/_lib/fetch-legal-page';
import RegistrationPage, { dynamic } from '@/app/registration/page';

vi.mock('@/app/legal/_lib/fetch-legal-page', () => ({ fetchLegalPage: vi.fn() }));

const fetchLegalPageMock = vi.mocked(fetchLegalPage);

async function renderedTermsVersion(): Promise<string | undefined> {
    const { container } = render(await RegistrationPage());

    return container.querySelector<HTMLInputElement>('input[name="termsVersion"]')?.value;
}

describe('RegistrationPage', () => {
    beforeEach(() => {
        fetchLegalPageMock.mockReset();
    });

    it('is never prerendered, because the image is built without Django', () => {
        expect(dynamic).toBe('force-dynamic');
    });

    it('sends the version of the Terms that are published now', async () => {
        fetchLegalPageMock.mockResolvedValue({
            title: 'Terms of Service',
            document_type: 'terms',
            version: '1.0',
            effective_date: '2026-12-30',
            summary_of_changes: '',
            last_published_at: null,
            body: [],
        });

        expect(await renderedTermsVersion()).toBe('1.0');
        expect(fetchLegalPageMock).toHaveBeenCalledWith('terms');
    });

    it('sends no version while no Terms are published', async () => {
        fetchLegalPageMock.mockResolvedValue(null);

        expect(await renderedTermsVersion()).toBe('');
    });
});

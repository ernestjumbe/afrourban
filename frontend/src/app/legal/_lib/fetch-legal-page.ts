import { getReservedServerConfig } from '@/lib/env';

import { LegalPageSchema, type LegalPage } from './schemas';
import type { LegalDocumentType } from './slugs';

/** Legal pages change rarely; re-check Django every five minutes. */
export const LEGAL_PAGE_REVALIDATE_SECONDS = 300;

const REQUEST_TIMEOUT_MS = 10_000;

/**
 * Fetch a published legal page from Django on the server (BFF).
 *
 * Returns `null` when the page is not published (404), when the API is
 * unreachable or not configured, or when the response fails validation, so
 * callers can render `notFound()` or hide optional UI.
 */
export async function fetchLegalPage(documentType: LegalDocumentType): Promise<LegalPage | null> {
    const apiUrl = getReservedServerConfig().apiUrl;

    if (!apiUrl) {
        return null;
    }

    let response: Response;

    try {
        response = await fetch(`${apiUrl}/legal/pages/${documentType}/`, {
            headers: { Accept: 'application/json' },
            next: { revalidate: LEGAL_PAGE_REVALIDATE_SECONDS },
            signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
        });
    } catch {
        return null;
    }

    if (!response.ok) {
        return null;
    }

    try {
        const parsed = LegalPageSchema.safeParse(await response.json());

        return parsed.success ? parsed.data : null;
    } catch {
        return null;
    }
}

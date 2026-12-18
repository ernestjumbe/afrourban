// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const { getReservedServerConfig } = vi.hoisted(() => ({ getReservedServerConfig: vi.fn() }));

vi.mock('@/lib/env', () => ({ getReservedServerConfig }));

import { GET } from '@/app/api/health/route';

const API_URL = 'http://backend:8000/api/v1';

describe('GET /api/health', () => {
    const fetchMock = vi.fn();

    beforeEach(() => {
        getReservedServerConfig.mockReset().mockReturnValue({ apiUrl: API_URL });
        fetchMock.mockReset();
        vi.stubGlobal('fetch', fetchMock);
    });

    afterEach(() => {
        vi.unstubAllGlobals();
    });

    it('is ok when Django readiness answers 200', async () => {
        fetchMock.mockResolvedValue(new Response(JSON.stringify({ status: 'ok', checks: {} }), { status: 200 }));

        const response = await GET();

        expect(response.status).toBe(200);
        expect(await response.json()).toEqual({ status: 'ok' });
        expect(fetchMock).toHaveBeenCalledWith(
            `${API_URL}/health/ready/`,
            expect.objectContaining({ cache: 'no-store', signal: expect.any(AbortSignal) }),
        );
    });

    it('is unavailable when Django readiness answers 503, without forwarding its body', async () => {
        fetchMock.mockResolvedValue(
            new Response(JSON.stringify({ status: 'unavailable', checks: { database: { ok: false, error: 'OperationalError' } } }), {
                status: 503,
            }),
        );

        const response = await GET();
        const body = await response.json();

        expect(response.status).toBe(503);
        expect(body).toEqual({ status: 'unavailable' });
    });

    it('is unavailable when the request throws', async () => {
        fetchMock.mockRejectedValue(new TypeError('fetch failed'));

        const response = await GET();

        expect(response.status).toBe(503);
    });

    it('is unavailable when the request times out', async () => {
        fetchMock.mockRejectedValue(new DOMException('The operation was aborted due to timeout', 'TimeoutError'));

        const response = await GET();

        expect(response.status).toBe(503);
    });

    it('is unavailable when API_URL is not configured or config is invalid', async () => {
        getReservedServerConfig.mockReturnValueOnce({ apiUrl: undefined });
        expect((await GET()).status).toBe(503);

        getReservedServerConfig.mockImplementationOnce(() => {
            throw new Error('Invalid frontend runtime configuration.');
        });
        expect((await GET()).status).toBe(503);
        expect(fetchMock).not.toHaveBeenCalled();
    });
});

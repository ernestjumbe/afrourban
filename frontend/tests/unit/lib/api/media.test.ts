// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { publicMediaUrl } from '@/lib/api/media';
import { resetRuntimeConfigForTests } from '@/lib/env';
import { GET } from '@/app/media/[...path]/route';

function params(path: string[]) {
    return { params: Promise.resolve({ path }) };
}

describe('media URLs', () => {
    const fetchMock = vi.fn<typeof fetch>();

    beforeEach(() => {
        vi.stubEnv('NODE_ENV', 'test');
        vi.stubEnv('FRONTEND_PORT', '3030');
        vi.stubEnv('SITE_URL', 'http://localhost:3030');
        vi.stubEnv('API_URL', 'http://backend:8000/api/v1');
        vi.stubGlobal('fetch', fetchMock);
        vi.spyOn(console, 'info').mockImplementation(() => undefined);
        fetchMock.mockReset();
        resetRuntimeConfigForTests();
    });

    afterEach(() => {
        vi.unstubAllEnvs();
        vi.unstubAllGlobals();
    });

    it('rewrites Django-hosted media to the same-origin proxy path', () => {
        expect(publicMediaUrl('http://backend:8000/media/avatars/a.png')).toBe('/media/avatars/a.png');
    });

    it('leaves other origins, non-media paths and empty values alone', () => {
        expect(publicMediaUrl('https://cdn.example.com/media/a.png')).toBe('https://cdn.example.com/media/a.png');
        expect(publicMediaUrl('http://backend:8000/static/a.png')).toBe('http://backend:8000/static/a.png');
        expect(publicMediaUrl(null)).toBeNull();
        expect(publicMediaUrl('')).toBeNull();
    });

    it('proxies media files from the Django origin', async () => {
        fetchMock.mockResolvedValue(new Response('png-bytes', { status: 200, headers: { 'content-type': 'image/png' } }));

        const response = await GET(new Request('http://localhost/media/avatars/a.png'), params(['avatars', 'a.png']));

        expect(fetchMock.mock.calls[0]?.[0]?.toString()).toBe('http://backend:8000/media/avatars/a.png');
        expect(response.status).toBe(200);
        expect(response.headers.get('content-type')).toBe('image/png');
        expect(response.headers.get('x-content-type-options')).toBe('nosniff');
        await expect(response.text()).resolves.toBe('png-bytes');
    });

    it('refuses path traversal without calling Django', async () => {
        const response = await GET(new Request('http://localhost/media/x'), params(['..', 'settings.py']));

        expect(response.status).toBe(404);
        expect(fetchMock).not.toHaveBeenCalled();
    });

    it('passes through missing files as 404 and network failures as 502', async () => {
        fetchMock.mockResolvedValueOnce(new Response('', { status: 404 }));
        expect((await GET(new Request('http://localhost/media/a'), params(['a']))).status).toBe(404);

        fetchMock.mockRejectedValueOnce(new Error('down'));
        expect((await GET(new Request('http://localhost/media/a'), params(['a']))).status).toBe(502);
    });
});

// @vitest-environment node
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

import { GET } from '@/app/quizzes/games/[code]/story/route';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';

import { finishedState, gamePlayer, gamePreview, questionState } from '../quizzes/game-fixtures';

vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn() }));
vi.mock('@/lib/env', () => ({ getRuntimeConfig: () => ({ siteUrl: 'https://afrourban.example' }) }));
vi.mock('@/lib/api/access-token', () => ({ readAccessToken: vi.fn() }));

const ok = (data: unknown) => ({ ok: true as const, status: 200, data });
const story = (code = 'K7MPQ4') => GET(new Request('http://localhost'), { params: Promise.resolve({ code }) });
const outside = vi.fn();
const realFetch = globalThis.fetch;

beforeEach(() => {
    vi.mocked(readAccessToken).mockResolvedValue('token');
    vi.mocked(djangoGet).mockReset();
    outside.mockReset();
    // `next/og` loads its own files through `fetch` too. Anything else is a request to another company.
    vi.stubGlobal('fetch', (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input instanceof Request ? input.url : input);

        if (/^https?:/.test(url)) {
            outside(url);
            return Promise.reject(new Error(`Request to ${url}`));
        }

        return realFetch(input, init);
    });
});

afterEach(() => vi.unstubAllGlobals());

it('draws a private picture of 1080 by 1920 without asking anyone for a font or emoji', async () => {
    const names = ['Amina 🎉', 'Selam ሰላም ተስፋዬ', 'محمد', 'Ọlá Ṣadé', 'x'.repeat(100), '王'];
    const game = {
        ...finishedState,
        players: names.map((name, index) => gamePlayer(index + 1, name)),
        results: names.map((name, index) => ({
            player_id: index + 1,
            name,
            place: index + 1,
            correct_count: 1,
            answer_time_ms: 1000,
            has_left: false,
        })),
    };
    vi.mocked(djangoGet).mockResolvedValue(ok(game));

    const response = await story();
    const bytes = new DataView(await response.arrayBuffer());

    expect([bytes.getUint32(16), bytes.getUint32(20)]).toEqual([1080, 1920]);
    expect(response.headers.get('cache-control')).toBe('private, no-store');
    expect(outside).not.toHaveBeenCalled();
});

it('is a 404 for everyone who did not finish the game', async () => {
    vi.mocked(djangoGet).mockResolvedValueOnce(ok(gamePreview)).mockResolvedValueOnce(ok(questionState));
    vi.mocked(djangoGet).mockResolvedValueOnce({ ok: false, status: 404, fieldErrors: {}, message: '' });
    expect((await story()).status).toBe(404);
    expect((await story()).status).toBe(404);
    expect((await story()).status).toBe(404);
    expect((await story('nope')).status).toBe(404);

    vi.mocked(readAccessToken).mockResolvedValue(null);
    expect((await story()).status).toBe(404);
    expect(djangoGet).toHaveBeenCalledTimes(3);
});

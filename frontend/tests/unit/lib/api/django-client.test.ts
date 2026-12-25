// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { z } from 'zod';

const mocks = vi.hoisted(() => ({
    getAccessToken: vi.fn(),
    currentPathname: vi.fn(),
    redirect: vi.fn((url: string) => {
        throw new Error(`NEXT_REDIRECT ${url}`);
    }),
}));

vi.mock('@/lib/api/access-token', () => ({
    getAccessToken: mocks.getAccessToken,
    currentPathname: mocks.currentPathname,
}));
vi.mock('next/navigation', () => ({ redirect: mocks.redirect }));

import { djangoGet, djangoPublicGet, djangoPublicPost, djangoSend } from '@/lib/api/django-client';
import { resetRuntimeConfigForTests } from '@/lib/env';

const API_URL = 'http://django.test/api/v1';
const profileSchema = z.object({ display_name: z.string() });

function jsonResponse(body: unknown, status = 200, contentType = 'application/json'): Response {
    return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': contentType } });
}

function problem(status: number, extra: Record<string, unknown>): Response {
    return jsonResponse(
        { type: 'about:blank', title: 'Error', status, instance: '/api/v1/profiles/me/', ...extra },
        status,
        'application/problem+json',
    );
}

describe('django api client', () => {
    const fetchMock = vi.fn<typeof fetch>();

    beforeEach(() => {
        vi.stubEnv('NODE_ENV', 'test');
        vi.stubEnv('FRONTEND_PORT', '3030');
        vi.stubEnv('SITE_URL', 'http://localhost:3030');
        vi.stubEnv('API_URL', API_URL);
        vi.stubGlobal('fetch', fetchMock);
        vi.spyOn(console, 'info').mockImplementation(() => undefined);
        resetRuntimeConfigForTests();
        mocks.getAccessToken.mockResolvedValue('access-token');
        mocks.currentPathname.mockResolvedValue('/account/profile');
    });

    afterEach(() => {
        fetchMock.mockReset();
        mocks.redirect.mockClear();
        vi.unstubAllEnvs();
        vi.unstubAllGlobals();
        vi.restoreAllMocks();
        resetRuntimeConfigForTests();
    });

    it('GETs with the bearer token and parses the body with the schema', async () => {
        fetchMock.mockResolvedValue(jsonResponse({ display_name: 'Kwame', extra: true }));

        await expect(djangoGet('/profiles/me/', profileSchema)).resolves.toEqual({
            ok: true,
            status: 200,
            data: { display_name: 'Kwame' },
        });

        const [url, init] = fetchMock.mock.calls[0];
        expect(url).toBe(`${API_URL}/profiles/me/`);
        expect(init).toMatchObject({
            method: 'GET',
            cache: 'no-store',
            headers: { Authorization: 'Bearer access-token', Accept: 'application/json' },
        });
        expect(init?.body).toBeUndefined();
    });

    it('calls public endpoints without a session', async () => {
        fetchMock.mockImplementation(async () => jsonResponse({ display_name: 'Ada' }));

        expect(await djangoPublicGet('/public/', profileSchema)).toMatchObject({ ok: true });
        expect(await djangoPublicPost('/public/', { id: 1 }, profileSchema)).toMatchObject({ ok: true });

        expect(fetchMock).toHaveBeenCalledTimes(2);
        fetchMock.mock.calls.forEach(([, init]) => expect(init?.headers).not.toHaveProperty('Authorization'));
        expect(mocks.getAccessToken).not.toHaveBeenCalled();
    });

    it('returns 502 when a 2xx body does not match the schema', async () => {
        fetchMock.mockResolvedValue(jsonResponse({ unexpected: 1 }));

        await expect(djangoGet('/profiles/me/', profileSchema)).resolves.toEqual({
            ok: false,
            status: 502,
            fieldErrors: {},
            message: 'Unexpected response from the server.',
        });
    });

    it('returns null data for a 204', async () => {
        fetchMock.mockResolvedValue(new Response(null, { status: 204 }));

        await expect(djangoSend('DELETE', '/profiles/me/avatar/', null)).resolves.toEqual({
            ok: true,
            status: 204,
            data: null,
        });
        expect(fetchMock.mock.calls[0][1]?.body).toBeUndefined();
    });

    it('sends JSON bodies with a JSON content type', async () => {
        fetchMock.mockResolvedValue(jsonResponse({ display_name: 'Ama' }));

        const result = await djangoSend('PATCH', '/profiles/me/', { display_name: 'Ama' }, profileSchema);

        expect(result).toEqual({ ok: true, status: 200, data: { display_name: 'Ama' } });
        const init = fetchMock.mock.calls[0][1];
        expect(init?.method).toBe('PATCH');
        expect(init?.headers).toMatchObject({ 'Content-Type': 'application/json' });
        expect(init?.body).toBe(JSON.stringify({ display_name: 'Ama' }));
    });

    it('passes FormData through without setting a content type', async () => {
        fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
        const form = new FormData();
        form.append('avatar', new Blob(['img'], { type: 'image/png' }), 'avatar.png');

        await djangoSend('POST', '/profiles/me/avatar/', form);

        const init = fetchMock.mock.calls[0][1];
        expect(init?.body).toBe(form);
        expect(init?.headers).not.toHaveProperty('Content-Type');
        expect(init?.headers).toMatchObject({ Authorization: 'Bearer access-token' });
    });

    it('normalises a plain DRF error dict', async () => {
        fetchMock.mockResolvedValue(
            jsonResponse({ name: ['This field is required.'], bio: 'Too long.', non_field_errors: ['Pick one.'] }, 400),
        );

        await expect(djangoSend('PATCH', '/profiles/me/', {})).resolves.toEqual({
            ok: false,
            status: 400,
            fieldErrors: {
                name: ['This field is required.'],
                bio: ['Too long.'],
                non_field_errors: ['Pick one.'],
            },
            message: 'Pick one.',
        });
    });

    it('normalises an RFC 9457 problem with nested errors and a code', async () => {
        fetchMock.mockResolvedValue(
            problem(400, {
                detail: 'Validation failed',
                code: 'invalid',
                errors: { username: ['Taken.'], address: { city: ['Required.'] } },
            }),
        );

        await expect(djangoSend('PATCH', '/profiles/me/', { username: 'x' })).resolves.toEqual({
            ok: false,
            status: 400,
            fieldErrors: { username: ['Taken.'], 'address.city': ['Required.'] },
            message: 'Please check the highlighted fields.',
            code: 'invalid',
        });
    });

    it('uses the problem detail as the message for a 409', async () => {
        fetchMock.mockResolvedValue(problem(409, { detail: 'Username recently changed.', code: 'username_cooldown' }));

        await expect(djangoSend('PATCH', '/users/me/', { username: 'y' })).resolves.toEqual({
            ok: false,
            status: 409,
            fieldErrors: {},
            message: 'Username recently changed.',
            code: 'username_cooldown',
        });
    });

    it('redirects to login on a 401', async () => {
        fetchMock.mockResolvedValue(problem(401, { detail: 'Token expired.', code: 'token_not_valid' }));

        await expect(djangoGet('/profiles/me/', profileSchema)).rejects.toThrow(
            'NEXT_REDIRECT /login?callbackUrl=%2Faccount%2Fprofile',
        );
    });

    it('returns a 404 failure with the problem code', async () => {
        fetchMock.mockResolvedValue(problem(404, { detail: 'No Organization matches.', code: 'not_found' }));

        await expect(djangoGet('/organizations/x/', profileSchema)).resolves.toEqual({
            ok: false,
            status: 404,
            fieldErrors: {},
            message: 'Not found.',
            code: 'not_found',
        });
    });

    it('asks the user to try later on a 429', async () => {
        fetchMock.mockResolvedValue(problem(429, { detail: 'Throttled.', code: 'throttled' }));

        await expect(djangoGet('/profiles/me/', profileSchema)).resolves.toMatchObject({
            ok: false,
            status: 429,
            message: 'Too many requests. Please try again later.',
        });
    });

    it('maps server errors to 503', async () => {
        fetchMock.mockResolvedValue(new Response('boom', { status: 500 }));

        await expect(djangoGet('/profiles/me/', profileSchema)).resolves.toEqual({
            ok: false,
            status: 503,
            fieldErrors: {},
            message: 'The service is unavailable. Please try again.',
        });
    });

    it('maps network errors to 503', async () => {
        fetchMock.mockRejectedValue(new TypeError('fetch failed'));

        await expect(djangoSend('POST', '/profiles/me/', { a: 1 })).resolves.toMatchObject({ ok: false, status: 503 });
    });

    it('returns 503 without calling Django when API_URL is missing', async () => {
        vi.stubEnv('API_URL', undefined);
        resetRuntimeConfigForTests();

        await expect(djangoGet('/profiles/me/', profileSchema)).resolves.toMatchObject({ ok: false, status: 503 });
        expect(fetchMock).not.toHaveBeenCalled();
    });
});

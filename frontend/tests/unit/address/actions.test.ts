import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({ djangoGet: vi.fn(), djangoSend: vi.fn() }));

vi.mock('@/lib/api/django-client', () => mocks);

import { searchAddresses, searchPlaces } from '@/components/address/actions';

const failure = { ok: false, status: 429, fieldErrors: {}, message: 'Too many requests.' };

beforeEach(() => vi.clearAllMocks());

describe('searchPlaces', () => {
    it('looks up towns and names them in full', async () => {
        const place = { id: 4, name: 'Leeds', region: 'England', country: 'United Kingdom' };
        mocks.djangoGet.mockResolvedValue({ ok: true, status: 200, data: { results: [place] } });

        expect(await searchPlaces(' Leeds & ')).toEqual({ ok: true, places: [{ id: 4, label: 'Leeds, England, United Kingdom' }] });
        expect(mocks.djangoGet).toHaveBeenCalledWith('/places/?search=Leeds+%26', expect.anything());
    });

    it('does not ask Django for text that cannot match, and reports a failure', async () => {
        for (const text of ['L ', 'x'.repeat(101), null as unknown as string]) {
            expect(await searchPlaces(text)).toEqual({ ok: true, places: [] });
        }

        expect(mocks.djangoGet).not.toHaveBeenCalled();
        mocks.djangoGet.mockResolvedValue(failure);
        expect(await searchPlaces('Leeds')).toEqual({ ok: false });
    });
});

describe('searchAddresses', () => {
    it('sends the trimmed text in the body, never in the web address', async () => {
        const data = { available: true, results: [] };
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 200, data });

        expect(await searchAddresses(' 12 Mare ')).toEqual(data);
        expect(mocks.djangoSend).toHaveBeenCalledWith('POST', '/places/addresses/', { search: '12 Mare' }, expect.anything());
    });

    it('does not ask Django for text that is too short, too long or not text', async () => {
        for (const text of ['12 ', 'x'.repeat(201), null as unknown as string]) {
            expect(await searchAddresses(text)).toEqual({ available: true, results: [] });
        }

        expect(mocks.djangoSend).not.toHaveBeenCalled();
    });

    it('turns every failure into "not available"', async () => {
        mocks.djangoSend.mockResolvedValue(failure);

        expect(await searchAddresses('12 Mare')).toEqual({ available: false, results: [] });
    });
});

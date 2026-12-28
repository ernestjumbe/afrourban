// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({ djangoSend: vi.fn(), djangoGet: vi.fn() }));
vi.mock('@/lib/api/django-client', () => mocks);

import { uploadRefusal, waitForImage } from '@/lib/images/ready';

const ID = '9aaa7b59-eb8f-47b5-a986-fd3a5fddee33';
const FAILED = { ok: false, pending: false, message: 'The upload did not finish. Try again.' };
const PENDING = { ok: false, pending: true, message: 'Your image is still being prepared. Press Upload to check again.' };

const answer = (status: string, failure_code = '') => ({ ok: true, status: 200, data: { status, failure_code } });
const failed = (status: number, extra = {}) => ({ ok: false as const, status, message: '', fieldErrors: {}, ...extra });

async function wait() {
    const result = waitForImage(ID);
    await vi.runAllTimersAsync();

    return result;
}

beforeEach(() => {
    vi.resetAllMocks();
    vi.useFakeTimers();
});

afterEach(() => {
    vi.useRealTimers();
});

describe('waitForImage', () => {
    it('finishes the upload, then asks until the image is ready', async () => {
        mocks.djangoSend.mockResolvedValue(answer('processing'));
        mocks.djangoGet.mockResolvedValueOnce(answer('processing')).mockResolvedValueOnce(answer('ready'));

        expect(await wait()).toEqual({ ok: true });
        expect(mocks.djangoSend.mock.calls[0]!.slice(0, 3)).toEqual(['POST', `/images/uploads/${ID}/finish/`, null]);
        expect(mocks.djangoGet).toHaveBeenCalledTimes(2);
        expect(mocks.djangoGet.mock.calls[0]![0]).toBe(`/images/uploads/${ID}/`);
    });

    it('does not ask again when the image is ready at once, as on a second press', async () => {
        mocks.djangoSend.mockResolvedValue(answer('ready'));

        expect(await wait()).toEqual({ ok: true });
        expect(mocks.djangoGet).not.toHaveBeenCalled();
    });

    it.each([
        ['too_large', 'Images must be 10 MB or smaller.'],
        ['wrong_type', 'Use a JPEG, PNG or WebP image.'],
        ['too_many_pixels', 'This image has too many pixels. Use a smaller version.'],
        ['unreadable', 'We could not read this image. Try another one.'],
        ['something_new', 'The upload did not finish. Try again.'],
    ])('explains %s', async (code, message) => {
        mocks.djangoSend.mockResolvedValue(answer('processing'));
        mocks.djangoGet.mockResolvedValue(answer('failed', code));

        expect(await wait()).toEqual({ ok: false, pending: false, message });
    });

    it('stops after 20 seconds and says that it can be asked again', async () => {
        mocks.djangoSend.mockResolvedValue(answer('processing'));
        mocks.djangoGet.mockResolvedValue(answer('processing'));
        const start = Date.now();

        expect(await wait()).toEqual(PENDING);
        expect(Date.now() - start).toBe(20_000);
        expect(mocks.djangoGet).toHaveBeenCalledTimes(40);
    });

    it('keeps asking while Django is away for a moment', async () => {
        mocks.djangoSend.mockResolvedValue(failed(503));
        mocks.djangoGet.mockResolvedValueOnce(failed(503)).mockResolvedValueOnce(answer('ready'));

        expect(await wait()).toEqual({ ok: true });
    });

    it.each([
        ['no file arrived', failed(409, { code: 'upload_missing' })],
        ['the upload is unknown', failed(404)],
        ['the upload was used already', answer('used')],
    ])('fails when %s', async (_name, reply) => {
        mocks.djangoSend.mockResolvedValue(reply);

        expect(await wait()).toEqual(FAILED);
        expect(mocks.djangoGet).not.toHaveBeenCalled();
    });

    it('never puts something else than an ID in the address', async () => {
        expect(await waitForImage('../../profiles/me')).toEqual(FAILED);
        expect(mocks.djangoSend).not.toHaveBeenCalled();
    });
});

describe('uploadRefusal', () => {
    it('keeps the upload only while it is being prepared', () => {
        expect(uploadRefusal(failed(409, { code: 'upload_not_ready' }))).toEqual({ status: 'error', pending: true, message: PENDING.message });
        expect(uploadRefusal(failed(400, { code: 'upload_not_usable' }))).toEqual({ status: 'error', message: FAILED.message });
        expect(uploadRefusal(failed(400, { fieldErrors: { upload_id: ['No.'] } }))).toEqual({ status: 'error', message: FAILED.message });
        expect(uploadRefusal(failed(403))).toBeNull();
    });
});

// @vitest-environment node
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({ djangoSend: vi.fn(), djangoGet: vi.fn() }));
vi.mock('@/lib/api/django-client', () => mocks);

import { startImageUpload } from '@/lib/images/actions';
import { StartedUploadSchema } from '@/lib/images/schemas';

const ID = '9aaa7b59-eb8f-47b5-a986-fd3a5fddee33';
const failed = (status: number, fieldErrors = {}) => ({ ok: false, status, message: 'From Django.', fieldErrors });

beforeEach(() => vi.resetAllMocks());

describe('startImageUpload', () => {
    it('asks Django where to send the file', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 201, data: { id: ID, url: 'https://bucket.test/', fields: { key: 'k' } } });

        expect(await startImageUpload('avatar', 'image/png', 10_485_760)).toEqual({
            ok: true,
            id: ID,
            target: { url: 'https://bucket.test/', fields: { key: 'k' } },
        });
        expect(mocks.djangoSend).toHaveBeenCalledWith(
            'POST',
            '/images/uploads/',
            { kind: 'avatar', content_type: 'image/png', size: 10_485_760 },
            StartedUploadSchema,
        );
    });

    it.each([
        ['image/gif', 10, 'Use a JPEG, PNG or WebP image.'],
        ['image/png', 10_485_761, 'Images must be 10 MB or smaller.'],
    ])('refuses %s of %i bytes without asking Django', async (type, size, message) => {
        expect(await startImageUpload('avatar', type, size)).toEqual({ ok: false, message });
        expect(mocks.djangoSend).not.toHaveBeenCalled();
    });

    it('shows what Django says, and its own words for too many uploads', async () => {
        mocks.djangoSend.mockResolvedValueOnce(failed(429));
        expect(await startImageUpload('avatar', 'image/png', 1)).toEqual({
            ok: false,
            message: 'You have uploaded many images. Try again later.',
        });

        mocks.djangoSend.mockResolvedValueOnce(failed(503));
        expect(await startImageUpload('avatar', 'image/png', 1)).toEqual({ ok: false, message: 'From Django.' });

        mocks.djangoSend.mockResolvedValueOnce(failed(400, { size: ['Too big.'] }));
        expect(await startImageUpload('avatar', 'image/png', 1)).toEqual({ ok: false, message: 'Too big.' });
    });
});

describe('the address to send the file to', () => {
    it.each([
        ['https://bucket.ams3.digitaloceanspaces.com/', true],
        [`/api/uploads/images/${ID}`, true],
        ['http://bucket.test/', false],
        ['/api/uploads/images/../../account', false],
        [`//evil.test/api/uploads/images/${ID}`, false],
        ['javascript:alert(1)', false],
        ['', false],
    ])('%s is allowed: %s', (url, isAllowed) => {
        expect(StartedUploadSchema.safeParse({ id: ID, url, fields: {} }).success).toBe(isAllowed);
    });
});

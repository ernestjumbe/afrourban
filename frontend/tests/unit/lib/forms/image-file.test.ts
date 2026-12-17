import { describe, expect, it } from 'vitest';

import {
    ALLOWED_IMAGE_TYPES,
    IMAGE_ACCEPT,
    ImageFileSchema,
    MAX_IMAGE_BYTES,
    validateImageFile,
} from '@/lib/forms/image-file';

function makeFile(size: number, type: string, name = 'image'): File {
    return new File([new Uint8Array(size)], name, { type });
}

describe('image-file constants', () => {
    it('exposes allowed types, max size and accept string', () => {
        expect(ALLOWED_IMAGE_TYPES).toEqual(['image/jpeg', 'image/png', 'image/webp']);
        expect(MAX_IMAGE_BYTES).toBe(5 * 1024 * 1024);
        expect(IMAGE_ACCEPT).toBe('image/jpeg,image/png,image/webp');
    });
});

describe('ImageFileSchema', () => {
    it.each(ALLOWED_IMAGE_TYPES)('accepts %s', (type) => {
        expect(ImageFileSchema.safeParse(makeFile(10, type)).success).toBe(true);
    });

    it('accepts a file of exactly 5 MB', () => {
        expect(ImageFileSchema.safeParse(makeFile(MAX_IMAGE_BYTES, 'image/png')).success).toBe(true);
    });

    it('rejects a file of 5 MB + 1 byte', () => {
        const result = ImageFileSchema.safeParse(makeFile(MAX_IMAGE_BYTES + 1, 'image/png'));
        expect(result.success).toBe(false);
        expect(result.error?.issues[0]?.message).toBe('Images must be 5 MB or smaller.');
    });

    it('rejects an empty file', () => {
        const result = ImageFileSchema.safeParse(makeFile(0, 'image/png'));
        expect(result.success).toBe(false);
        expect(result.error?.issues[0]?.message).toBe('Choose an image to upload.');
    });

    it('rejects a GIF', () => {
        const result = ImageFileSchema.safeParse(makeFile(10, 'image/gif'));
        expect(result.success).toBe(false);
        expect(result.error?.issues[0]?.message).toBe('Use a JPEG, PNG or WebP image.');
    });

    it('rejects non-File values', () => {
        for (const value of [null, undefined, 'file.png', {}, new Blob(['x'], { type: 'image/png' })]) {
            expect(ImageFileSchema.safeParse(value).success).toBe(false);
        }
    });
});

describe('validateImageFile', () => {
    it('returns null for a valid image', () => {
        expect(validateImageFile(makeFile(1024, 'image/jpeg'))).toBeNull();
        expect(validateImageFile(makeFile(MAX_IMAGE_BYTES, 'image/webp'))).toBeNull();
    });

    it('returns the first error message for invalid input', () => {
        expect(validateImageFile(makeFile(0, 'image/gif'))).toBe('Choose an image to upload.');
        expect(validateImageFile(makeFile(10, 'image/gif'))).toBe('Use a JPEG, PNG or WebP image.');
        expect(validateImageFile(makeFile(MAX_IMAGE_BYTES + 1, 'image/jpeg'))).toBe(
            'Images must be 5 MB or smaller.',
        );
        expect(validateImageFile(undefined)).toBe(
            'Choose an image to upload.',
        );
        expect(validateImageFile('not-a-file')).toBe('Choose an image to upload.');
    });
});

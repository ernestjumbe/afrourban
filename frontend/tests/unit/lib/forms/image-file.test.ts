import { describe, expect, it } from 'vitest';

import { ALLOWED_IMAGE_TYPES, IMAGE_ACCEPT, IMAGE_HINT, MAX_IMAGE_BYTES, validateImageFile } from '@/lib/forms/image-file';

const file = (size: number, type = 'image/png') => ({ size, type });

describe('the rules for images', () => {
    it('are 10 MB of JPEG, PNG or WebP, and the hint says so', () => {
        expect(MAX_IMAGE_BYTES).toBe(10_485_760);
        expect(IMAGE_ACCEPT).toBe('image/jpeg,image/png,image/webp');
        expect(IMAGE_HINT).toBe('JPEG, PNG or WebP, up to 10 MB.');
    });
});

describe('validateImageFile', () => {
    it.each(ALLOWED_IMAGE_TYPES)('accepts %s of exactly 10 MB', (type) => {
        expect(validateImageFile(file(10_485_760, type))).toBeNull();
    });

    it('refuses one byte more', () => {
        expect(validateImageFile(file(10_485_761))).toBe('Images must be 10 MB or smaller.');
    });

    it('refuses an empty file and other types', () => {
        expect(validateImageFile(file(0))).toBe('Choose an image to upload.');
        expect(validateImageFile(file(10, 'image/gif'))).toBe('Use a JPEG, PNG or WebP image.');
        expect(validateImageFile(file(10, ''))).toBe('Use a JPEG, PNG or WebP image.');
    });
});

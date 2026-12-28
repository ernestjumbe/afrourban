// The rules for every image people upload (client + server safe: no Node-only or next/* imports).

export const ALLOWED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'] as const;

/** 10 MB. Django and the storage refuse more, also when this check is skipped. */
export const MAX_IMAGE_BYTES = 10 * 1024 * 1024;

/** Value for `<input type="file" accept>`. */
export const IMAGE_ACCEPT = ALLOWED_IMAGE_TYPES.join(',');

/** Shown under every image field before a file is chosen. */
export const IMAGE_HINT = 'JPEG, PNG or WebP, up to 10 MB.';

export const IMAGE_REQUIRED_MESSAGE = 'Choose an image to upload.';
export const IMAGE_TYPE_MESSAGE = 'Use a JPEG, PNG or WebP image.';
export const IMAGE_SIZE_MESSAGE = 'Images must be 10 MB or smaller.';

/** What is wrong with a chosen file, or null when it can be uploaded. */
export function validateImageFile(file: Pick<File, 'type' | 'size'>): string | null {
    if (file.size === 0) {
        return IMAGE_REQUIRED_MESSAGE;
    }

    if (!ALLOWED_IMAGE_TYPES.some((type) => type === file.type)) {
        return IMAGE_TYPE_MESSAGE;
    }

    return file.size > MAX_IMAGE_BYTES ? IMAGE_SIZE_MESSAGE : null;
}

import { z } from 'zod';

// Shared image upload rules (client + server safe: no Node-only or next/* imports).

export const ALLOWED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'] as const;

export type AllowedImageType = (typeof ALLOWED_IMAGE_TYPES)[number];

export const MAX_IMAGE_BYTES = 5 * 1024 * 1024;

/** Value for `<input type="file" accept>`. */
export const IMAGE_ACCEPT = ALLOWED_IMAGE_TYPES.join(',');

export const IMAGE_REQUIRED_MESSAGE = 'Choose an image to upload.';
export const IMAGE_TYPE_MESSAGE = 'Use a JPEG, PNG or WebP image.';
export const IMAGE_SIZE_MESSAGE = 'Images must be 5 MB or smaller.';

function isAllowedImageType(type: string): type is AllowedImageType {
    return (ALLOWED_IMAGE_TYPES as readonly string[]).includes(type);
}

export const ImageFileSchema = z
    .instanceof(File, { message: IMAGE_REQUIRED_MESSAGE })
    .superRefine((file, ctx) => {
        if (file.size === 0) {
            ctx.addIssue({ code: z.ZodIssueCode.custom, message: IMAGE_REQUIRED_MESSAGE });
            return;
        }
        if (!isAllowedImageType(file.type)) {
            ctx.addIssue({ code: z.ZodIssueCode.custom, message: IMAGE_TYPE_MESSAGE });
            return;
        }
        if (file.size > MAX_IMAGE_BYTES) {
            ctx.addIssue({ code: z.ZodIssueCode.custom, message: IMAGE_SIZE_MESSAGE });
        }
    });

/** Returns the first validation error message, or null when the file is valid. */
export function validateImageFile(file: unknown): string | null {
    const result = ImageFileSchema.safeParse(file);
    if (result.success) {
        return null;
    }
    return result.error.issues[0]?.message ?? IMAGE_REQUIRED_MESSAGE;
}

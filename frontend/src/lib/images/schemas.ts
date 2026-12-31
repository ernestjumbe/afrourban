import { z } from 'zod';

import { ALLOWED_IMAGE_TYPES, IMAGE_SIZE_MESSAGE, IMAGE_TYPE_MESSAGE, MAX_IMAGE_BYTES } from '@/lib/forms/image-file';

/* The answers of the images API: `backend/apps/images/serializers.py`. Client and server safe. */

export const ImageKindSchema = z.enum(['avatar', 'organization_logo', 'organization_cover', 'event_cover', 'quiz_choice', 'quiz_question']);

export type ImageKind = z.infer<typeof ImageKindSchema>;

export const UploadIdSchema = z.string().uuid();

/** What the browser says about the file. The worker checks the file itself. */
export const StartInputSchema = z.object({
    kind: ImageKindSchema,
    content_type: z.enum(ALLOWED_IMAGE_TYPES, { message: IMAGE_TYPE_MESSAGE }),
    size: z.number().int().min(1).max(MAX_IMAGE_BYTES, IMAGE_SIZE_MESSAGE),
});

const LOCAL_UPLOAD_PATH = /^\/api\/uploads\/images\/[0-9a-f-]{36}$/i;

/** Storage in production, our own route in local development. The browser sends the file nowhere else. */
function isUploadAddress(value: string): boolean {
    return LOCAL_UPLOAD_PATH.test(value) || (URL.canParse(value) && new URL(value).protocol === 'https:');
}

/** `POST /images/uploads/`. */
export const StartedUploadSchema = z.object({
    id: UploadIdSchema,
    url: z.string().refine(isUploadAddress),
    fields: z.record(z.string()),
});

export type UploadTarget = Pick<z.infer<typeof StartedUploadSchema>, 'url' | 'fields'>;

/** `POST /images/uploads/{id}/finish/` and `GET /images/uploads/{id}/`. */
export const UploadStatusSchema = z.object({
    status: z.enum(['pending', 'processing', 'ready', 'failed', 'used']),
    failure_code: z.string(),
});

export type UploadStatus = z.infer<typeof UploadStatusSchema>;

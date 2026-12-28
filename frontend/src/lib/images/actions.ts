'use server';

import { djangoSend } from '@/lib/api/django-client';

import { TOO_MANY_UPLOADS_MESSAGE, UPLOAD_FAILED_MESSAGE } from './messages';
import { StartInputSchema, StartedUploadSchema, type ImageKind, type UploadTarget } from './schemas';

export type StartImageUploadResult = { ok: true; id: string; target: UploadTarget } | { ok: false; message: string };

/**
 * Ask Django where the browser may send one image. Only this small request goes
 * through our server: the file itself goes from the browser to the storage.
 */
export async function startImageUpload(kind: ImageKind, contentType: string, size: number): Promise<StartImageUploadResult> {
    const input = StartInputSchema.safeParse({ kind, content_type: contentType, size });

    if (!input.success) {
        return { ok: false, message: input.error.issues[0]?.message ?? UPLOAD_FAILED_MESSAGE };
    }

    const result = await djangoSend('POST', '/images/uploads/', input.data, StartedUploadSchema);

    if (!result.ok) {
        if (result.status === 429) {
            return { ok: false, message: TOO_MANY_UPLOADS_MESSAGE };
        }

        // Django names a field that people do not see, such as `size`.
        return { ok: false, message: Object.values(result.fieldErrors)[0]?.[0] ?? result.message };
    }

    const { id, url, fields } = result.data;

    return { ok: true, id, target: { url, fields } };
}

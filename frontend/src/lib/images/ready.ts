import { djangoGet, djangoSend, type ApiFailure, type ApiResult } from '@/lib/api/django-client';
import type { FormState } from '@/lib/forms/form-state';

import { failureMessage, STILL_PREPARING_MESSAGE, UPLOAD_FAILED_MESSAGE } from './messages';
import { UploadIdSchema, UploadStatusSchema, type UploadStatus } from './schemas';

/* Server only: called by the actions that attach an image to a profile, business or event. */

const POLL_INTERVAL_MS = 500;
const MAX_WAIT_MS = 20_000;

type NotReady = { ok: false; pending: boolean; message: string };

const STILL_PREPARING: NotReady = { ok: false, pending: true, message: STILL_PREPARING_MESSAGE };
const FAILED: NotReady = { ok: false, pending: false, message: UPLOAD_FAILED_MESSAGE };

/** What an answer means, or null while there is nothing to say yet. */
function outcome(result: ApiResult<UploadStatus>): { ok: true } | NotReady | null {
    if (!result.ok) {
        // The upload may be fine when Django is away for a moment, so ask again.
        return result.status >= 500 || result.status === 429 ? null : FAILED;
    }

    switch (result.data.status) {
        case 'ready':
            return { ok: true };
        case 'failed':
            return { ok: false, pending: false, message: failureMessage(result.data.failure_code) };
        case 'used':
            return FAILED;
        default:
            return null;
    }
}

/**
 * Tell Django that the file has arrived, then wait until the worker has prepared
 * it. `pending` means that asking again later with the same ID makes sense.
 */
export async function waitForImage(uploadId: string): Promise<{ ok: true } | NotReady> {
    if (!UploadIdSchema.safeParse(uploadId).success) {
        return FAILED;
    }

    const deadline = Date.now() + MAX_WAIT_MS;
    const path = `/images/uploads/${uploadId}/`;
    let result = outcome(await djangoSend('POST', `${path}finish/`, null, UploadStatusSchema));

    while (!result && Date.now() + POLL_INTERVAL_MS <= deadline) {
        await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS));
        result = outcome(await djangoGet(path, UploadStatusSchema));
    }

    return result ?? STILL_PREPARING;
}

/** The answer of an upload action. With `pending`, the field keeps the upload to check it again. */
export type ImageActionState = FormState & { pending?: boolean };

export function notReadyState({ message, pending }: NotReady): ImageActionState {
    return pending ? { status: 'error', message, pending } : { status: 'error', message };
}

/** The state when Django refuses the upload itself, or null when something else is wrong. */
export function uploadRefusal(result: ApiFailure): ImageActionState | null {
    if (result.code === 'upload_not_ready') {
        return notReadyState(STILL_PREPARING);
    }

    return result.code === 'upload_not_usable' || result.fieldErrors.upload_id ? notReadyState(FAILED) : null;
}

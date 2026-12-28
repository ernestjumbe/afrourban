'use server';

import { revalidatePath } from 'next/cache';

import { djangoSend } from '@/lib/api/django-client';
import { formDataToStrings, formError, formSuccess, zodFieldErrors, type FormState } from '@/lib/forms/form-state';
import { notReadyState, uploadRefusal, waitForImage, type ImageActionState } from '@/lib/images/ready';

import { AvatarResponseSchema, PROFILE_FIELDS, ProfileInputSchema, ProfileSchema } from './_lib/schemas';

const PROFILE_PATH = '/account/profile';
const FIELD_ERROR_MESSAGE = 'Please check the highlighted fields.';

/**
 * Save the editable profile fields. Runs only on the Next.js server: input is
 * validated with Zod, then PATCHed to Django with the session's access token.
 */
export async function updateProfile(_prevState: FormState, formData: FormData): Promise<FormState> {
    const parsed = ProfileInputSchema.safeParse(formDataToStrings(formData, PROFILE_FIELDS));

    if (!parsed.success) {
        return formError(FIELD_ERROR_MESSAGE, zodFieldErrors(parsed.error));
    }

    const result = await djangoSend('PATCH', '/profiles/me/', parsed.data, ProfileSchema);

    if (!result.ok) {
        const hasFieldErrors = Object.keys(result.fieldErrors).length > 0;

        return formError(result.message, hasFieldErrors ? result.fieldErrors : undefined);
    }

    revalidatePath(PROFILE_PATH);

    return formSuccess('Profile saved.');
}

/** Attach an uploaded image as the avatar. The browser has already sent the file to the storage. */
export async function uploadAvatar(uploadId: string): Promise<ImageActionState> {
    const ready = await waitForImage(uploadId);

    if (!ready.ok) {
        return notReadyState(ready);
    }

    const result = await djangoSend('POST', '/profiles/me/avatar/', { upload_id: uploadId }, AvatarResponseSchema);

    if (!result.ok) {
        return uploadRefusal(result) ?? formError(result.message);
    }

    revalidatePath(PROFILE_PATH);

    return formSuccess('Avatar updated.');
}

/** Remove the current avatar. */
export async function removeAvatar(): Promise<FormState> {
    const result = await djangoSend('DELETE', '/profiles/me/avatar/', null);

    if (!result.ok) {
        return formError(result.message);
    }

    revalidatePath(PROFILE_PATH);

    return formSuccess('Avatar removed.');
}

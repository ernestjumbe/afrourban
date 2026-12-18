'use server';

import { revalidatePath } from 'next/cache';

import { unstable_update } from '@/auth';
import { djangoSend } from '@/lib/api/django-client';
import { formDataToStrings, formError, formSuccess, zodFieldErrors, type FormState } from '@/lib/forms/form-state';

import { formatChangeDate, readableCooldownMessage, splitFieldErrors } from './_lib/format';
import {
    PASSWORD_FIELDS,
    PasswordChangeInputSchema,
    USERNAME_FIELDS,
    UsernameChangeResponseSchema,
    UsernameInputSchema,
    type UsernameFormState,
} from './_lib/schemas';

const SETTINGS_PATH = '/account/settings';
const CHECK_FIELDS_MESSAGE = 'Please check the highlighted fields.';

/**
 * Change the signed-in user's username (`PATCH /auth/username/`, FR-19).
 * On success the Auth.js session is updated so the new username shows without
 * signing in again.
 */
export async function changeUsername(_prev: UsernameFormState, formData: FormData): Promise<UsernameFormState> {
    const raw = formDataToStrings(formData, USERNAME_FIELDS);
    const values = { username: raw.username };
    const parsed = UsernameInputSchema.safeParse(raw);

    if (!parsed.success) {
        return { ...formError(CHECK_FIELDS_MESSAGE, zodFieldErrors(parsed.error)), values };
    }

    const result = await djangoSend('PATCH', '/auth/username/', parsed.data, UsernameChangeResponseSchema);

    if (!result.ok) {
        if (result.code === 'cooldown_active') {
            return {
                ...formError('Your username was not changed.', { username: [readableCooldownMessage(result.message)] }),
                values,
            };
        }

        const { fieldErrors, other } = splitFieldErrors(result.fieldErrors, USERNAME_FIELDS);
        const message = other.length > 0 ? other.join(' ') : result.message;

        return {
            ...formError(message, Object.keys(fieldErrors).length > 0 ? fieldErrors : undefined),
            values,
        };
    }

    const { username, next_allowed_at: nextAllowedAt } = result.data;

    await unstable_update({ user: { username } });
    revalidatePath(SETTINGS_PATH);

    const nextDate = formatChangeDate(nextAllowedAt);

    return {
        ...formSuccess(
            nextDate
                ? `Username changed to ${username}. You can change it again on ${nextDate}.`
                : `Username changed to ${username}.`,
        ),
        values: { username },
    };
}

/**
 * Change the signed-in user's password (`POST /auth/password/change/`,
 * FR-20/21). Django does not revoke tokens, so the user stays signed in.
 * The returned state never contains a password.
 */
export async function changePassword(_prev: FormState, formData: FormData): Promise<FormState> {
    const parsed = PasswordChangeInputSchema.safeParse(formDataToStrings(formData, PASSWORD_FIELDS));

    if (!parsed.success) {
        return formError(CHECK_FIELDS_MESSAGE, zodFieldErrors(parsed.error));
    }

    const result = await djangoSend('POST', '/auth/password/change/', parsed.data);

    if (!result.ok) {
        const { fieldErrors, other } = splitFieldErrors(result.fieldErrors, PASSWORD_FIELDS);
        const message = other.length > 0 ? other.join(' ') : result.message;

        return formError(message, Object.keys(fieldErrors).length > 0 ? fieldErrors : undefined);
    }

    return formSuccess('Password changed.');
}

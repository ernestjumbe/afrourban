'use server';

import { revalidatePath } from 'next/cache';

import { djangoSend } from '@/lib/api/django-client';
import { formError, formSuccess, type FormState } from '@/lib/forms/form-state';
import { PrivacySchema } from '@/lib/members/schemas';

import { PARTS } from './_lib/settings';

/** Save all five settings at once. A box that is not in the form is off. */
export async function updatePrivacy(_prev: FormState, formData: FormData): Promise<FormState> {
    const isOn = (name: string) => formData.get(name) === 'on';
    const body = {
        // Under 18 the switch cannot be changed, so it is not sent at all.
        ...(isOn('is_locked') ? {} : { is_private: isOn('is_private') }),
        ...Object.fromEntries(PARTS.map(({ name }) => [name, isOn(name)])),
    };
    const result = await djangoSend('PATCH', '/members/me/privacy/', body, PrivacySchema);

    if (!result.ok) {
        return formError(result.message);
    }

    revalidatePath('/account/privacy');

    return formSuccess(result.data.is_private ? 'Saved. Your profile is private.' : 'Saved. Your profile is public.');
}

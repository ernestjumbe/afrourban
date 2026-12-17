'use client';

import { useActionState } from 'react';

import { FormMessage, SubmitButton } from '@/components/account';
import { initialFormState, type FormState } from '@/lib/forms/form-state';

import { changePassword } from '../actions';
import { PASSWORD_MIN_LENGTH } from '../_lib/schemas';
import { SettingsField } from './SettingsField';

/**
 * Password change form (FR-20/21).
 *
 * `'use client'` boundary: `useActionState` holds the server action's result.
 * Passwords are never sent back from the action; React resets the form after
 * each submission, so the fields are empty again once a change succeeds.
 */
export function PasswordForm() {
    const [state, formAction] = useActionState<FormState, FormData>(changePassword, initialFormState);
    const errors = state.fieldErrors ?? {};

    return (
        <form action={formAction} noValidate className="flex flex-col gap-5">
            <FormMessage status={state.status} message={state.message} />
            <SettingsField
                id="settings-old-password"
                name="old_password"
                label="Current password"
                type="password"
                autoComplete="current-password"
                errors={errors.old_password}
            />
            <SettingsField
                id="settings-new-password"
                name="new_password"
                label="New password"
                type="password"
                autoComplete="new-password"
                hint={`At least ${PASSWORD_MIN_LENGTH} characters. Avoid common or all-number passwords.`}
                errors={errors.new_password}
            />
            <SettingsField
                id="settings-new-password-confirm"
                name="new_password_confirm"
                label="Confirm new password"
                type="password"
                autoComplete="new-password"
                errors={errors.new_password_confirm}
            />
            <div>
                <SubmitButton pendingLabel="Saving…">Change password</SubmitButton>
            </div>
        </form>
    );
}

'use client';

import { useActionState } from 'react';

import { FormMessage, SubmitButton } from '@/components/account';
import { displayFontClass } from '@/lib/display-font';
import { initialFormState } from '@/lib/forms/form-state';

import { changeUsername } from '../actions';
import type { UsernameFormState } from '../_lib/schemas';
import { SettingsField } from './SettingsField';

type UsernameFormProps = {
    /** Current username from the session; `''` when the session predates the claim. */
    currentUsername: string;
};

/**
 * Username change form (FR-19).
 *
 * `'use client'` boundary: `useActionState` holds the server action's result.
 * React resets the form after each submission, so the field's default value
 * comes from the last submitted username (kept on failure) or the current one.
 */
export function UsernameForm({ currentUsername }: UsernameFormProps) {
    const [state, formAction] = useActionState<UsernameFormState, FormData>(changeUsername, initialFormState);
    const defaultValue = state.values?.username ?? currentUsername;
    // The render that follows a change still reads the old session cookie, so show the saved name.
    const shownUsername = state.status === 'success' && state.values?.username ? state.values.username : currentUsername;

    return (
        <form action={formAction} noValidate className="flex flex-col gap-5">
            <div>
                <p className="fact-term m-0">Current username</p>
                <p className={`fact-value ${displayFontClass(shownUsername)}`}>{shownUsername || 'Not set'}</p>
            </div>
            <FormMessage status={state.status} message={state.message} />
            <SettingsField
                id="settings-username"
                name="username"
                label="New username"
                type="text"
                autoComplete="username"
                defaultValue={defaultValue}
                hint="3–30 characters: letters, numbers, '_' or '.'. Must include a letter and cannot start with '.'."
                errors={state.fieldErrors?.username}
            />
            <div>
                <SubmitButton pendingLabel="Saving…">Change username</SubmitButton>
            </div>
        </form>
    );
}

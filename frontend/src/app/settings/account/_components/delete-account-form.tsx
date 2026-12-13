'use client';

import Link from 'next/link';
import { signOut } from 'next-auth/react';
import { useActionState, useEffect, useState } from 'react';

import { requestAccountDeletionAction } from '../actions';
import { DELETE_CONFIRMATION, DeleteAccountInputSchema } from '../_lib/schemas';
import { IDLE_STATE } from '../_lib/types';

type DeleteAccountFormProps = {
    graceDays: number;
};

/**
 * Password plus a typed `DELETE`, then schedule the deletion.
 *
 * `'use client'` boundary: keeps the inputs controlled so the destructive
 * button stays disabled until both are valid. On success this form signs out
 * through Auth.js on the client, which clears the cookie and the client session
 * the header reads, then loads the notice page.
 */
export function DeleteAccountForm({ graceDays }: DeleteAccountFormProps) {
    const [password, setPassword] = useState('');
    const [confirm, setConfirm] = useState('');
    const [state, formAction, isPending] = useActionState(requestAccountDeletionAction, IDLE_STATE);
    const fieldErrors = state.status === 'error' ? state.fieldErrors : {};
    const formError = state.status === 'error' ? state.formError : null;
    const isLeaving = state.status === 'scheduled';
    const canSubmit = DeleteAccountInputSchema.safeParse({ password, confirm }).success && !isPending && !isLeaving;

    useEffect(() => {
        if (state.status === 'scheduled') {
            void signOut({ redirectTo: state.redirectTo });
        }
    }, [state]);

    return (
        <form action={formAction} className="registration-form__fields account-panel__spaced" noValidate>
            <p className="account-warning">
                Your account will be switched off now and deleted for good in {graceDays} days. You will be signed out immediately.
            </p>

            <Field id="delete-password" label="Password" error={fieldErrors.password?.[0]}>
                <input
                    id="delete-password"
                    name="password"
                    type="password"
                    className="registration-input"
                    placeholder="Your password"
                    autoComplete="current-password"
                    value={password}
                    aria-invalid={Boolean(fieldErrors.password)}
                    aria-describedby={fieldErrors.password ? 'delete-password-error' : undefined}
                    disabled={isPending}
                    onChange={(event) => setPassword(event.target.value)}
                />
            </Field>

            <Field
                id="delete-confirm"
                label={`Type ${DELETE_CONFIRMATION} to confirm`}
                error={fieldErrors.confirm?.[0]}
            >
                <input
                    id="delete-confirm"
                    name="confirm"
                    className="registration-input"
                    placeholder={DELETE_CONFIRMATION}
                    autoComplete="off"
                    autoCapitalize="characters"
                    spellCheck={false}
                    value={confirm}
                    aria-invalid={Boolean(fieldErrors.confirm)}
                    aria-describedby={fieldErrors.confirm ? 'delete-confirm-error' : undefined}
                    disabled={isPending}
                    onChange={(event) => setConfirm(event.target.value)}
                />
            </Field>

            {formError && (
                <div className="registration-error-box" role="alert">
                    <p>{formError}</p>
                </div>
            )}

            <div className="account-actions account-actions--stacked">
                <button type="submit" className="account-danger-button" disabled={!canSubmit}>
                    {isPending || isLeaving ? 'Scheduling deletion…' : 'Delete my account'}
                </button>
                <Link href="/" className="account-text-button">
                    Keep my account
                </Link>
            </div>
        </form>
    );
}

function Field({ id, label, error, children }: { id: string; label: string; error?: string; children: React.ReactNode }) {
    return (
        <label className="registration-field" htmlFor={id}>
            <span className="registration-field__label">{label}</span>
            <div className={error ? 'registration-input-shell registration-input-shell--error' : 'registration-input-shell'}>{children}</div>
            {error && (
                <p id={`${id}-error`} className="registration-field__error" role="alert">
                    {error}
                </p>
            )}
        </label>
    );
}

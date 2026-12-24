'use client';

import Link from 'next/link';
import { useActionState } from 'react';

import { SubmitButton } from '@/components/account';

import { ResetField } from '../../_components/ResetField';
import { confirmPasswordResetAction } from '../actions';
import { type ConfirmResetState, INVALID_LINK_MESSAGE } from '../_lib/messages';
import { PASSWORD_MIN_LENGTH } from '../_lib/schemas';

const IDLE: ConfirmResetState = { status: 'idle' };

/**
 * New password form for an emailed link.
 * `'use client'` boundary: shows pending, success and error states.
 */
export function ConfirmResetForm({ token }: { token: string }) {
    const [state, formAction] = useActionState(confirmPasswordResetAction, IDLE);

    if (state.status === 'changed') {
        return (
            <div className="registration-form__fields account-panel__spaced" role="status">
                <div className="passkey-panel__note">
                    <p>Your password is changed.</p>
                </div>
                <Link href="/login" className="btn registration-submit">
                    Log in
                </Link>
            </div>
        );
    }

    if (state.status === 'invalid-link') {
        return <InvalidResetLink />;
    }

    const error = state.status === 'error' ? state : null;

    return (
        <form action={formAction} className="registration-form__fields account-panel__spaced" noValidate>
            <input type="hidden" name="token" value={token} />

            {error?.message && (
                <div className="registration-error-box" role="alert">
                    <p>{error.message}</p>
                </div>
            )}

            <ResetField
                id="reset-password"
                name="password"
                label="New password"
                type="password"
                autoComplete="new-password"
                hint={`At least ${PASSWORD_MIN_LENGTH} characters. Avoid common or all-number passwords.`}
                errors={error?.fieldErrors?.password}
            />
            <ResetField
                id="reset-password-confirm"
                name="password_confirm"
                label="Confirm new password"
                type="password"
                autoComplete="new-password"
                errors={error?.fieldErrors?.password_confirm}
            />

            <SubmitButton className="registration-submit" pendingLabel="Saving…">
                Set new password
            </SubmitButton>
        </form>
    );
}

/** A missing, used or expired link. Shared with the page's no-token state. */
export function InvalidResetLink() {
    return (
        <div className="registration-form__fields account-panel__spaced">
            <div className="registration-error-box" role="alert">
                <p>{INVALID_LINK_MESSAGE}</p>
            </div>
            <Link href="/password-reset" className="btn registration-submit">
                Get a new link
            </Link>
        </div>
    );
}

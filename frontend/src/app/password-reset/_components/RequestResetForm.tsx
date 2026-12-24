'use client';

import Link from 'next/link';
import { useActionState } from 'react';

import { SubmitButton } from '@/components/account';

import { requestPasswordResetAction } from '../actions';
import type { RequestResetState } from '../_lib/schemas';
import { ResetField } from './ResetField';

const IDLE: RequestResetState = { status: 'idle' };

/**
 * Email form for a reset link.
 * `'use client'` boundary: shows pending, sent and error states.
 */
export function RequestResetForm() {
    const [state, formAction] = useActionState(requestPasswordResetAction, IDLE);

    if (state.status === 'sent') {
        return (
            <div className="registration-form__fields account-panel__spaced" role="status">
                <div className="passkey-panel__note">
                    <p>Check your email. If an account uses that address, we have sent a link to set a new password.</p>
                </div>
                <Link href="/login" className="btn registration-submit">
                    Back to log in
                </Link>
            </div>
        );
    }

    const error = state.status === 'error' ? state : null;

    return (
        <form action={formAction} className="registration-form__fields account-panel__spaced" noValidate>
            {error?.message && (
                <div className="registration-error-box" role="alert">
                    <p>{error.message}</p>
                </div>
            )}

            <ResetField
                id="reset-email"
                name="email"
                label="Email"
                type="email"
                autoComplete="email"
                defaultValue={error?.email}
                errors={error?.emailErrors}
            />

            <SubmitButton className="registration-submit" pendingLabel="Sending…">
                Send reset link
            </SubmitButton>
        </form>
    );
}

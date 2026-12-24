'use client';

import Link from 'next/link';
import { useActionState } from 'react';

import { cancelAccountDeletionAction } from '../actions';
import type { CancelDeletionState } from '../_lib/messages';

const IDLE: CancelDeletionState = { status: 'idle' };

/**
 * One button that posts the emailed token to the cancel Server Action.
 * `'use client'` boundary: shows pending, success and error states.
 */
export function CancelDeletionForm({ token }: { token: string }) {
    const [state, formAction, isPending] = useActionState(cancelAccountDeletionAction, IDLE);

    if (state.status === 'cancelled') {
        return (
            <div className="registration-form__fields account-panel__spaced" role="status">
                <div className="passkey-panel__note">
                    <p>Your account is safe. The deletion is cancelled and you can log in again.</p>
                </div>
                <Link href="/login" className="btn registration-submit">
                    Log in
                </Link>
            </div>
        );
    }

    if (state.status === 'error' && !state.canRetry) {
        return <InvalidLink message={state.message} />;
    }

    return (
        <form action={formAction} className="registration-form__fields account-panel__spaced">
            <input type="hidden" name="token" value={token} />

            {state.status === 'error' && (
                <div className="registration-error-box" role="alert">
                    <p>{state.message}</p>
                </div>
            )}

            <button type="submit" className="btn registration-submit" disabled={isPending}>
                {isPending ? 'Keeping your account…' : 'Keep my account'}
            </button>
        </form>
    );
}

/** A refused link: offer only what can still work. Shared with the page's no-token state. */
export function InvalidLink({ message }: { message: string }) {
    return (
        <div className="registration-form__fields account-panel__spaced">
            <div className="registration-error-box" role="alert">
                <p>{message}</p>
            </div>
            <div className="account-actions account-actions--stacked">
                <Link href="/login" className="btn registration-submit">
                    Log in
                </Link>
                <Link href="/" className="account-text-button">
                    Back to AfroUrban
                </Link>
            </div>
        </div>
    );
}

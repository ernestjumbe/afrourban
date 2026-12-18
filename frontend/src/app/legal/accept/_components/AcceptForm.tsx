'use client';

import { useActionState } from 'react';
import { signOut } from 'next-auth/react';

import { acceptTermsAction, type AcceptTermsState } from '../actions';

const INITIAL_STATE: AcceptTermsState = { error: null };

type AcceptFormProps = {
    version: string;
    callbackUrl: string;
};

/** Accept (gold primary) or sign out (secondary). `'use client'` for form state and sign-out. */
export function AcceptForm({ version, callbackUrl }: AcceptFormProps) {
    const [state, formAction, isPending] = useActionState(acceptTermsAction, INITIAL_STATE);

    return (
        <form action={formAction}>
            <input type="hidden" name="version" value={version} />
            <input type="hidden" name="callbackUrl" value={callbackUrl} />

            {state.error && (
                <p className="legal-accept__error" role="alert">
                    {state.error}
                </p>
            )}

            <div className="legal-accept__actions">
                <button type="submit" className="legal-accept__primary" disabled={isPending}>
                    {isPending ? 'Saving…' : 'I accept'}
                </button>
                <button type="button" className="legal-accept__secondary" onClick={() => signOut({ callbackUrl: '/' })} disabled={isPending}>
                    Sign out
                </button>
            </div>
        </form>
    );
}

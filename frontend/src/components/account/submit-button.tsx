'use client';

import { Loader2 } from 'lucide-react';
import type { ReactNode } from 'react';
import { useFormStatus } from 'react-dom';

import { buttonClassName, type ButtonVariant } from './styles';

export type SubmitButtonProps = {
    children: ReactNode;
    /** Label shown while the parent form is submitting (defaults to `Saving…`). */
    pendingLabel?: string;
    variant?: ButtonVariant;
    className?: string;
};

/**
 * Submit button that reflects its parent `<form>`'s pending state.
 *
 * `'use client'` boundary: `useFormStatus` is a client hook.
 */
export function SubmitButton({ children, pendingLabel = 'Saving…', variant = 'primary', className }: SubmitButtonProps) {
    const { pending } = useFormStatus();

    return (
        <button
            type="submit"
            disabled={pending}
            aria-busy={pending}
            className={`${buttonClassName(variant)}${pending ? ' cursor-progress' : ''}${className ? ` ${className}` : ''}`}
        >
            {pending ? (
                <>
                    <Loader2 aria-hidden="true" className="h-5 w-5 animate-spin" />
                    {pendingLabel}
                </>
            ) : (
                children
            )}
        </button>
    );
}

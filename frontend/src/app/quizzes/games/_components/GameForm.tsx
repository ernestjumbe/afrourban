'use client';

import { useActionState } from 'react';

import { FormMessage } from '@/components/account/form-message';
import { initialFormState, type FormState } from '@/lib/forms/form-state';

type GameFormProps = {
    action: (state: FormState, formData: FormData) => Promise<FormState>;
    label: string;
    pendingLabel: string;
    /** The one value the form sends. */
    name: string;
    value: string | number;
    className?: string;
};

/** One button that sends one value: create a game, or join it. */
export function GameForm({ action, label, pendingLabel, name, value, className = 'btn' }: GameFormProps) {
    const [state, formAction, isPending] = useActionState(action, initialFormState);

    return (
        <form action={formAction} className="start-quiz">
            <input type="hidden" name={name} value={value} />
            <button type="submit" disabled={isPending} className={className}>
                {isPending ? pendingLabel : label}
            </button>
            <FormMessage status={state.status} message={state.message} />
        </form>
    );
}

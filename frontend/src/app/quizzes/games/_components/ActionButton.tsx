'use client';

import { useState } from 'react';

import { FormMessage } from '@/components/account/form-message';

import type { GameActionResult } from '../_lib/action-result';

type ActionButtonProps = {
    label: string;
    /** Who the action is about, for screen readers: several rows have the same button. */
    about?: string;
    onPress: () => Promise<GameActionResult>;
    /** Replaces the button once it is done. */
    doneMessage?: string;
};

/** The button that does something that cannot be undone. The words beside it say what happens. */
export function ActionButton({ label, about, onPress, doneMessage }: ActionButtonProps) {
    const [isPending, setIsPending] = useState(false);
    const [isDone, setIsDone] = useState(false);
    const [error, setError] = useState('');

    const press = async () => {
        if (isPending) {
            return;
        }

        setIsPending(true);
        setError('');

        const result = await onPress();

        setIsPending(false);

        if (result.ok) {
            setIsDone(true);
        } else {
            setError(result.message);
        }
    };

    if (isDone && doneMessage) {
        return <FormMessage status="success" message={doneMessage} />;
    }

    return (
        <>
            <button type="button" onClick={() => void press()} aria-disabled={isPending} className="btn btn-danger">
                {isPending ? 'One moment…' : label}
                {about ? <span className="sr-only"> {about}</span> : null}
            </button>
            <FormMessage status="error" message={error} />
        </>
    );
}

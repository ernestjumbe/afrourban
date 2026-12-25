'use client';

import { useActionState } from 'react';

import { FormMessage } from '@/components/account/form-message';
import { initialFormState } from '@/lib/forms/form-state';

import { startQuizAction } from '../actions';

type StartQuizFormProps = {
    quizId: number;
    label: string;
    className?: string;
};

export function StartQuizForm({ quizId, label, className = 'btn' }: StartQuizFormProps) {
    const [state, formAction, isPending] = useActionState(startQuizAction, initialFormState);

    return (
        <form action={formAction} className="start-quiz">
            <input type="hidden" name="quiz_id" value={quizId} />
            <button type="submit" disabled={isPending} className={className}>
                {isPending ? 'Starting…' : label}
            </button>
            <FormMessage status={state.status} message={state.message} />
        </form>
    );
}

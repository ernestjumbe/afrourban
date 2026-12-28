import { useEffect, useRef } from 'react';

import type { FormState } from '@/lib/forms/form-state';

/**
 * Take people to the result of a long form. The button is disabled while the
 * form is sent, which drops the keyboard focus. Afterwards the focus goes to the
 * first field with an error, or back to the button, where the message stands.
 *
 * Give the returned ref to the `<form>`, and put `FormMessage` just above its
 * button. A field with an error needs `aria-invalid`. Import this file itself: the
 * index is also read by Server Components, which cannot use hooks.
 */
export function useFormResult(state: FormState) {
    const form = useRef<HTMLFormElement>(null);

    useEffect(() => {
        if (state.status === 'idle') {
            return;
        }

        const target =
            (state.status === 'error' ? form.current?.querySelector<HTMLElement>('[aria-invalid="true"]') : null) ??
            form.current?.querySelector<HTMLElement>('button[type="submit"]');

        target?.focus();
    }, [state]);

    return form;
}

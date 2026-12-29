'use client';

import { useRef, useState, type ReactNode } from 'react';
import { flushSync } from 'react-dom';

type CollapsibleFormProps = {
    /** The search or filters in the address. A new one closes the form again. */
    search: string;
    /** The button, such as "Change search". */
    label: string;
    /** A form with the words in a field named `q`, which takes the focus. */
    children: ReactNode;
};

/**
 * On a phone a search or filter form is taller than the screen, so with results it is one
 * button until that is pressed. Wide screens, and browsers without JavaScript, always show
 * the form (`styles/list.css`).
 *
 * `'use client'` boundary: it remembers which search the form was opened for.
 */
export function CollapsibleForm({ search, label, children }: CollapsibleFormProps) {
    const [openFor, setOpenFor] = useState<string | null>(null);
    const form = useRef<HTMLDivElement>(null);

    function open() {
        // The form has to be on screen before it can take the focus.
        flushSync(() => setOpenFor(search));
        form.current?.querySelector<HTMLInputElement>('input[name="q"]')?.focus();
    }

    return (
        <div className="form-collapse" data-open={openFor === search}>
            <button type="button" onClick={open} className="btn btn-line form-collapse__button">
                {label}
            </button>
            <div ref={form} className="form-collapse__form">
                {children}
            </div>
        </div>
    );
}

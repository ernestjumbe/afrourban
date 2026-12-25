'use client';

import { useRef, useState, type ReactNode } from 'react';
import { flushSync } from 'react-dom';

type CollapsibleSearchProps = {
    /** The search in the address. A new search closes the form again. */
    search: string;
    children: ReactNode;
};

/**
 * On a phone the form is taller than the screen, so with results it is one
 * "Change search" button until it is pressed. Wide screens always show the form
 * (`styles/search.css`).
 *
 * `'use client'` boundary: it remembers which search the form was opened for.
 */
export function CollapsibleSearch({ search, children }: CollapsibleSearchProps) {
    const [openFor, setOpenFor] = useState<string | null>(null);
    const form = useRef<HTMLDivElement>(null);

    function open() {
        // The form has to be on screen before it can take the focus.
        flushSync(() => setOpenFor(search));
        form.current?.querySelector<HTMLInputElement>('input[name="q"]')?.focus();
    }

    return (
        <div className="search-collapse" data-open={openFor === search}>
            <button type="button" onClick={open} className="btn btn-line search-collapse__button">
                Change search
            </button>
            <div ref={form} className="search-collapse__form">
                {children}
            </div>
        </div>
    );
}

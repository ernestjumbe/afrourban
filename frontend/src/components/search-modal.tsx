'use client';

import { useEffect, useRef } from 'react';
import Form from 'next/form';
import { X } from 'lucide-react';

import { SearchFields } from '@/components/search-fields';

type SearchModalProps = {
    isOpen: boolean;
    onClose: () => void;
};

/** Full-screen search. The results are on `/search`. */
export function SearchModal({ isOpen, onClose }: SearchModalProps) {
    return isOpen ? <SearchDialog onClose={onClose} /> : null;
}

function SearchDialog({ onClose }: { onClose: () => void }) {
    const dialogRef = useRef<HTMLDialogElement>(null);

    useEffect(() => {
        const dialog = dialogRef.current;

        // showModal keeps focus inside and returns it on close; jsdom does not have it.
        if (dialog && !dialog.open) {
            dialog.showModal?.();
        }

        dialog?.querySelector<HTMLInputElement>('input[name="q"]')?.focus();
    }, []);

    return (
        <dialog ref={dialogRef} className="search-dialog" aria-label="Search" onClose={onClose}>
            <div className="page-width">
                <div className="search-dialog__bar">
                    <button type="button" onClick={() => dialogRef.current?.close()} className="icon-button" aria-label="Close search">
                        <X size={28} aria-hidden="true" />
                    </button>
                </div>
                {/* The dialog tells us it closed a moment later, so the form is still here to be read and sent. */}
                <Form action="/search" className="search-dialog__body list-filters search-form" onSubmit={() => dialogRef.current?.close()}>
                    <h2 className="title search-dialog__title">Search</h2>
                    <SearchFields />
                    <button type="submit" className="btn">
                        Search
                    </button>
                </Form>
            </div>
        </dialog>
    );
}

'use client';

import { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';

type SearchModalProps = {
    isOpen: boolean;
    onClose: () => void;
};

/**
 * Full-screen search. There is no search service yet, so it says that instead
 * of leaving someone waiting for results.
 */
export function SearchModal({ isOpen, onClose }: SearchModalProps) {
    return isOpen ? <SearchDialog onClose={onClose} /> : null;
}

function SearchDialog({ onClose }: { onClose: () => void }) {
    const [query, setQuery] = useState('');
    const dialogRef = useRef<HTMLDialogElement>(null);
    const inputRef = useRef<HTMLInputElement>(null);

    useEffect(() => {
        const dialog = dialogRef.current;

        // showModal keeps focus inside and returns it on close; jsdom does not have it.
        if (dialog && !dialog.open) {
            dialog.showModal?.();
        }

        inputRef.current?.focus();
    }, []);

    return (
        <dialog ref={dialogRef} className="search-dialog" aria-label="Search" onClose={onClose}>
            <div className="page-width">
                <div className="search-dialog__bar">
                    <button type="button" onClick={() => dialogRef.current?.close()} className="icon-button" aria-label="Close search">
                        <X size={28} aria-hidden="true" />
                    </button>
                </div>
                <div className="search-dialog__body">
                    <input
                        ref={inputRef}
                        type="text"
                        inputMode="search"
                        enterKeyHint="search"
                        value={query}
                        onChange={(event) => setQuery(event.target.value)}
                        aria-label="Search AfroUrban"
                        aria-describedby="search-status"
                        placeholder="Search"
                        className="search-dialog__input"
                    />
                    <p id="search-status" className="reading" role="status">
                        {query.trim()
                            ? `Nothing to show for “${query.trim()}”. No stories, quizzes, events or businesses are published yet.`
                            : 'There is nothing to search yet. Stories, quizzes, events and businesses will show up here once they are published.'}
                    </p>
                </div>
            </div>
        </dialog>
    );
}

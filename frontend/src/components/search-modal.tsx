'use client';

import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import Form from 'next/form';
import { usePathname, useSearchParams } from 'next/navigation';
import { X } from 'lucide-react';

import { parseSearchParams } from '@/app/search/_lib/params';
import { suggestPlaces } from '@/app/search/actions';
import { SearchFields } from '@/components/search-fields';
import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';

type SearchModalProps = {
    isOpen: boolean;
    onClose: () => void;
};

/** Full-screen search. The results are on `/search`, and there it starts with the search on the page. */
export function SearchModal({ isOpen, onClose }: SearchModalProps) {
    return isOpen ? <SearchDialog onClose={onClose} /> : null;
}

function SearchDialog({ onClose }: { onClose: () => void }) {
    const dialogRef = useRef<HTMLDialogElement>(null);
    const address = useSearchParams();
    const current = usePathname() === '/search' ? parseSearchParams(Object.fromEntries(address)) : undefined;
    const [places, setPlaces] = useState<string[]>([]);

    useEffect(() => {
        const dialog = dialogRef.current;

        // showModal keeps focus inside and returns it on close; jsdom does not have it.
        if (dialog && !dialog.open) {
            dialog.showModal?.();
        }

        dialog?.querySelector<HTMLInputElement>('input[name="q"]')?.focus();
    }, []);

    useEffect(() => {
        if (!EVENTS_AND_BRAND_SPACES_ENABLED) {
            return;
        }

        let isHere = true;

        // Suggestions only: any place can be typed without them.
        suggestPlaces().then(
            (found) => isHere && setPlaces(found),
            () => undefined,
        );

        return () => {
            isHere = false;
        };
    }, []);

    // In a filled search field, some browsers use Escape to clear it instead of closing the dialog.
    function closeOnEscape(event: KeyboardEvent) {
        if (event.key === 'Escape') {
            event.preventDefault();
            dialogRef.current?.close();
        }
    }

    return (
        <dialog ref={dialogRef} className="search-dialog" aria-label="Search" onClose={onClose} onKeyDown={closeOnEscape}>
            <div className="page-width">
                <div className="search-dialog__bar">
                    <button type="button" onClick={() => dialogRef.current?.close()} className="icon-button" aria-label="Close search">
                        <X size={28} aria-hidden="true" />
                    </button>
                </div>
                {/* The dialog tells us it closed a moment later, so the form is still here to be read and sent. */}
                <Form action="/search" className="search-dialog__body list-filters search-form" onSubmit={() => dialogRef.current?.close()}>
                    <h2 className="title search-dialog__title">Search</h2>
                    <SearchFields values={current} placeListId="search-dialog-places" />
                    <datalist id="search-dialog-places">
                        {places.map((place) => (
                            <option key={place} value={place} />
                        ))}
                    </datalist>
                    <button type="submit" className="btn">
                        Search
                    </button>
                </Form>
            </div>
        </dialog>
    );
}

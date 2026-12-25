'use client';

import { useEffect, useRef, useState, type KeyboardEvent } from 'react';

import type { PlaceOption, PlaceSearchResult } from '../_lib/types';

const MIN_LENGTH = 2;
const TYPING_PAUSE_MS = 250;
/** No choice is marked. */
const NONE = -1;

type PlacePickerProps = {
    id: string;
    /** The saved place, or empty strings. */
    initialId: string;
    initialLabel: string;
    hasError: boolean;
    describedBy?: string;
    search: (text: string) => Promise<PlaceSearchResult>;
};

/**
 * Choose a town from the standard list. Submits `place_id`, and `place_label`
 * so the text is still there after an error.
 *
 * `'use client'` boundary: a combobox that asks the server for choices as
 * someone types. The arrow keys mark a choice, and Enter or Tab takes the marked
 * one. Only a single choice is marked by itself, so nobody saves a town they did
 * not pick. Typing again clears the chosen place, so text and place never disagree.
 */
export function PlacePicker({ id, initialId, initialLabel, hasError, describedBy, search }: PlacePickerProps) {
    const [text, setText] = useState(initialLabel);
    const [placeId, setPlaceId] = useState(initialId);
    const [options, setOptions] = useState<PlaceOption[]>([]);
    const [active, setActive] = useState(NONE);
    const [isOpen, setIsOpen] = useState(false);
    const [status, setStatus] = useState('');
    const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
    // Only the answer to the latest request counts; leaving the field counts as a newer one.
    const latest = useRef(0);
    const list = useRef<HTMLUListElement>(null);

    function cancel() {
        clearTimeout(timer.current);
        latest.current += 1;
    }

    useEffect(() => () => clearTimeout(timer.current), []);

    // The list can be longer than its box, so keep the marked choice in sight. jsdom cannot scroll.
    useEffect(() => {
        if (isOpen) {
            list.current?.children[active]?.scrollIntoView?.({ block: 'nearest' });
        }
    }, [active, isOpen]);

    function close() {
        cancel();
        setIsOpen(false);
        setStatus('');
    }

    async function load(value: string, request: number) {
        const result = await search(value).catch((): PlaceSearchResult => ({ ok: false }));

        if (request !== latest.current) {
            return;
        }

        const found = result.ok ? result.places : [];

        setOptions(found);
        setActive(found.length === 1 ? 0 : NONE);
        setIsOpen(found.length > 0);

        if (!result.ok) {
            setStatus('The list of towns is not available. Please try again.');
        } else if (found.length === 0) {
            setStatus('No town starts with this. Try another spelling, or the nearest larger town.');
        } else {
            setStatus(found.length === 1 ? '1 town found.' : `${found.length} towns found.`);
        }
    }

    function searchSoon(value: string) {
        cancel();
        const request = latest.current;

        if (value.trim().length >= MIN_LENGTH) {
            timer.current = setTimeout(() => void load(value, request), TYPING_PAUSE_MS);
        }
    }

    function change(value: string) {
        setText(value);
        setPlaceId('');
        setIsOpen(false);
        setStatus('');
        searchSoon(value);
    }

    function choose(option: PlaceOption) {
        close();
        setText(option.label);
        setPlaceId(String(option.id));
    }

    function handleKey(event: KeyboardEvent) {
        if (!isOpen) {
            return;
        }

        const marked = options[active];

        if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            const next = event.key === 'ArrowDown' ? active + 1 : active - 1;

            event.preventDefault();
            setActive(next < 0 ? options.length - 1 : next % options.length);
        } else if (event.key === 'Enter') {
            // Never send the form while someone is still choosing.
            event.preventDefault();

            if (marked) {
                choose(marked);
            }
        } else if (event.key === 'Tab' && !event.shiftKey && marked) {
            choose(marked);
        } else if (event.key === 'Escape') {
            event.preventDefault();
            close();
        }
    }

    const listId = `${id}-list`;

    return (
        <div className="place-picker">
            <input type="hidden" name="place_id" value={placeId} />
            <div className={`registration-input-shell${hasError ? ' registration-input-shell--error' : ''}`}>
                <input
                    id={id}
                    name="place_label"
                    type="text"
                    role="combobox"
                    className="registration-input"
                    value={text}
                    maxLength={200}
                    autoComplete="off"
                    aria-autocomplete="list"
                    aria-expanded={isOpen}
                    aria-controls={listId}
                    aria-activedescendant={isOpen && active !== NONE ? `${listId}-${active}` : undefined}
                    aria-invalid={hasError}
                    aria-describedby={describedBy}
                    onChange={(event) => change(event.target.value)}
                    onFocus={() => (placeId ? undefined : searchSoon(text))}
                    onBlur={close}
                    onKeyDown={handleKey}
                />
            </div>
            <ul ref={list} id={listId} role="listbox" aria-label="Towns and cities" className="place-picker__list" hidden={!isOpen}>
                {options.map((option, index) => (
                    <li
                        key={option.id}
                        id={`${listId}-${index}`}
                        role="option"
                        aria-selected={index === active}
                        className="place-picker__option"
                        // Keep the focus in the field, or it would close the list before the click.
                        onMouseDown={(event) => event.preventDefault()}
                        onClick={() => choose(option)}
                    >
                        {option.label}
                    </li>
                ))}
            </ul>
            {/* The number of choices is plain to see, so only screen readers are told. */}
            <p role="status" className={isOpen ? 'sr-only' : 'registration-field__hint'}>
                {status}
            </p>
        </div>
    );
}

'use client';

import { useState } from 'react';

import type { PlaceOption, PlaceSearchResult } from './schemas';
import { useCombobox, type SearchAnswer } from './use-combobox';

type PlacePickerProps = {
    id: string;
    /** The saved place, or empty strings. To set another one later, give the field a new `key` as well. */
    initialId: string;
    initialLabel: string;
    hasError: boolean;
    describedBy?: string;
    search: (text: string) => Promise<PlaceSearchResult>;
    /** Told about every change by the person. `id` is empty while the text is not a chosen town. */
    onChange?: (place: { id: string; label: string }) => void;
};

/**
 * Choose a town from the standard list. Submits `place_id`, and `place_label`
 * so the text is still there after an error.
 *
 * `'use client'` boundary: a combobox that asks the server for choices as
 * someone types. Only a single choice is marked by itself, so nobody saves a
 * town they did not pick. Typing again clears the chosen place, so text and
 * place never disagree.
 */
export function PlacePicker({ id, initialId, initialLabel, hasError, describedBy, search, onChange }: PlacePickerProps) {
    const [placeId, setPlaceId] = useState(initialId);

    function change(place: { id: string; label: string }) {
        setPlaceId(place.id);
        onChange?.(place);
    }

    async function find(text: string): Promise<SearchAnswer<PlaceOption>> {
        const result = await search(text).catch((): PlaceSearchResult => ({ ok: false }));

        if (!result.ok) {
            return {
                choices: [],
                message: { text: 'The list of towns is not available. Please try again.', isShown: true },
            };
        }

        const { places } = result;

        if (places.length === 0) {
            return {
                choices: [],
                message: {
                    text: 'No town starts with this. Try another spelling, or the nearest larger town.',
                    isShown: true,
                },
            };
        }

        return {
            choices: places,
            message: { text: places.length === 1 ? '1 town found.' : `${places.length} towns found.` },
        };
    }

    const { choices, message, inputProps, listProps, optionProps, statusProps } = useCombobox<PlaceOption>({
        id,
        initialText: initialLabel,
        isChosen: placeId !== '',
        minLength: 2,
        pauseMs: 250,
        search: find,
        marksOnlyChoice: true,
        textOf: (option) => option.label,
        onType: (label) => change({ id: '', label }),
        onChoose: (option) => change({ id: String(option.id), label: option.label }),
    });

    return (
        <div className="place-picker">
            <input type="hidden" name="place_id" value={placeId} />
            <div className={`registration-input-shell${hasError ? ' registration-input-shell--error' : ''}`}>
                <input
                    {...inputProps}
                    name="place_label"
                    className="registration-input"
                    maxLength={200}
                    aria-invalid={hasError}
                    aria-describedby={describedBy}
                />
            </div>
            <ul {...listProps} aria-label="Towns and cities">
                {choices.map((option, index) => (
                    <li key={option.id} {...optionProps(index)}>
                        {option.label}
                    </li>
                ))}
            </ul>
            <p {...statusProps}>{message.text}</p>
        </div>
    );
}

'use client';

import { useState } from 'react';

import { addressText, type Address, type AddressSearchResult } from './schemas';
import { useCombobox, type SearchAnswer } from './use-combobox';

const UNAVAILABLE = 'Address search is not available right now. Enter the address below.';
const NOTHING_FOUND = 'No address found. Try another spelling, or enter the address below.';

type AddressPickerProps = {
    id: string;
    describedBy?: string;
    /** Addresses the account used before, latest first. Without them an empty field offers nothing. */
    previous?: Address[];
    search: (text: string) => Promise<AddressSearchResult>;
    /** Fill in the address fields. They stay visible and can be edited. */
    onChoose: (address: Address) => void;
};

/** Lower case, without accents, so that "Malmo" finds "Malmö". */
function plain(text: string): string {
    return text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
}

/** The addresses that hold every typed word. */
function withEveryWord(addresses: Address[], text: string): Address[] {
    const words = plain(text).split(/[\s,]+/).filter(Boolean);

    return addresses.filter((address) => {
        const line = plain(addressText(address));

        return words.every((word) => line.includes(word));
    });
}

/** Said after a choice. The town field shows the rest. */
function chosenMessage({ place, place_is_nearest }: Address) {
    if (!place) {
        return { text: 'The address is filled in below. Choose the town or city yourself.', isShown: true };
    }

    return {
        text: `The address is filled in below.${place_is_nearest ? ' The town is the nearest one in our list.' : ''}`,
        isShown: true,
    };
}

/**
 * Find an address and fill in the fields below it. The typed text has no
 * `name`, so it is not sent with the form.
 *
 * `'use client'` boundary: a combobox that asks our server for choices as
 * someone types. Addresses used before show at once and need no request.
 */
export function AddressPicker({ id, describedBy, previous = [], search, onChoose }: AddressPickerProps) {
    const [isChosen, setIsChosen] = useState(false);

    async function find(text: string): Promise<SearchAnswer<Address>> {
        const { available, results } = await search(text).catch(
            (): AddressSearchResult => ({ available: false, results: [] }),
        );

        if (!available) {
            return { choices: [], message: { text: UNAVAILABLE, isShown: true } };
        }

        const count = results.length + withEveryWord(previous, text).length;

        return {
            choices: results,
            message:
                count === 0
                    ? { text: NOTHING_FOUND, isShown: true }
                    : { text: count === 1 ? '1 address found.' : `${count} addresses found.` },
        };
    }

    const { choices, message, inputProps, listProps, optionProps, statusProps } = useCombobox<Address>({
        id,
        isChosen,
        minLength: 3,
        pauseMs: 300,
        search: find,
        instant: (text) => withEveryWord(previous, text),
        textOf: addressText,
        onType: () => setIsChosen(false),
        onChoose: (address) => {
            setIsChosen(true);
            onChoose(address);

            return chosenMessage(address);
        },
    });

    const previousCount = withEveryWord(previous, inputProps.value).length;
    const groups = [
        { name: 'Used before', key: 'previous', first: 0, addresses: choices.slice(0, previousCount) },
        { name: 'Suggestions', key: 'suggestions', first: previousCount, addresses: choices.slice(previousCount) },
    ];

    return (
        <div className="place-picker place-picker--address">
            {/* Geoapify and the licence of its map data ask for these. Above the field they never lie under the list,
                and Tab goes from the field straight to what it fills in. */}
            <p className="place-picker__credits">
                <a href="https://www.geoapify.com/" rel="noopener noreferrer" target="_blank">
                    Powered by Geoapify
                </a>{' '}
                <a href="https://www.openstreetmap.org/copyright" rel="noopener noreferrer" target="_blank">
                    © OpenStreetMap
                </a>
            </p>
            <div className="registration-input-shell">
                <input
                    {...inputProps}
                    className="registration-input"
                    maxLength={200}
                    aria-describedby={describedBy}
                    onKeyDown={(event) => {
                        // People press Enter to search. That must not send a form they have not filled in.
                        if (event.key === 'Enter') {
                            event.preventDefault();
                        }

                        inputProps.onKeyDown(event);
                    }}
                />
            </div>
            <p {...statusProps}>{message.text}</p>
            <div {...listProps} aria-label="Addresses">
                {groups.map(({ name, key, first, addresses }) =>
                    addresses.length > 0 ? (
                        <div key={key} role="group" aria-labelledby={`${id}-${key}`}>
                            <p id={`${id}-${key}`} role="presentation" className="place-picker__group">
                                {name}
                            </p>
                            {addresses.map((address, index) => (
                                <div key={index} {...optionProps(first + index)}>
                                    {addressText(address)}
                                </div>
                            ))}
                        </div>
                    ) : null,
                )}
            </div>
        </div>
    );
}

'use client';

import { useState } from 'react';

import { describedBy, FormField, inputShellClassName } from '@/components/account/form-field';

import { AddressPicker } from './AddressPicker';
import { PlacePicker } from './PlacePicker';
import {
    placeLabel,
    townName,
    POSTCODE_MAX_LENGTH,
    STREET_MAX_LENGTH,
    VENUE_MAX_LENGTH,
    type Address,
    type AddressFieldValues,
    type AddressSearchResult,
    type PlaceSearchResult,
} from './schemas';

type AddressFieldsProps = {
    idPrefix: string;
    /** Read once. With a `venue` there is a field for it. */
    initialValues: AddressFieldValues;
    errors: Record<string, string[]>;
    streetLabel: string;
    streetHint?: string;
    /** What the town is for, and what to do when it is not in the list. */
    townHint: string;
    /** Addresses the account used before. */
    previous?: Address[];
    /** Server action behind the town field. */
    searchPlaces: (text: string) => Promise<PlaceSearchResult>;
    /** Server action behind "Find the address". */
    searchAddresses: (text: string) => Promise<AddressSearchResult>;
    /** Gets the name of the chosen town, or nothing when there is none. */
    onTownChange?: (town: string) => void;
};

/** What a chosen address puts in the fields. */
function chosenValues(chosen: Address, current: AddressFieldValues, chosenVenue: string): AddressFieldValues {
    const { street, venue, postcode, place, latitude, longitude } = chosen;
    const fields = {
        address_postcode: (postcode ?? '').slice(0, POSTCODE_MAX_LENGTH),
        place_id: place ? String(place.id) : '',
        place_label: place ? placeLabel(place) : '',
        latitude: String(latitude ?? ''),
        longitude: String(longitude ?? ''),
    };

    if (current.venue === undefined) {
        // Without a field for the venue, its name can stand in for the street.
        return { ...fields, address_street: (street ?? venue ?? '').slice(0, STREET_MAX_LENGTH) };
    }

    // An address without a name leaves one that was typed, but not that of the address before it.
    const typedVenue = current.venue === chosenVenue ? '' : current.venue;

    return {
        ...fields,
        venue: (venue ?? typedVenue).slice(0, VENUE_MAX_LENGTH),
        address_street: (street ?? '').slice(0, STREET_MAX_LENGTH),
    };
}

/**
 * The address search with the fields that a chosen address fills in. Every
 * field stays visible, and can be filled in by hand.
 *
 * `'use client'` boundary: the fields are controlled, because a chosen address
 * fills them in. So they also survive React's form reset after an action.
 */
export function AddressFields({
    idPrefix,
    initialValues,
    errors,
    streetLabel,
    streetHint,
    townHint,
    previous,
    searchPlaces,
    searchAddresses,
    onTownChange,
}: AddressFieldsProps) {
    const [address, setAddress] = useState(initialValues);
    const [chosenVenue, setChosenVenue] = useState('');
    const [isNearestTown, setIsNearestTown] = useState(false);
    // The town field keeps its own text. A new key gives it the town of the chosen address.
    const [choiceCount, setChoiceCount] = useState(0);

    function choose(chosen: Address) {
        setAddress((current) => chosenValues(chosen, current, chosenVenue));
        setChosenVenue((chosen.venue ?? '').slice(0, VENUE_MAX_LENGTH));
        setIsNearestTown(chosen.place !== null && chosen.place_is_nearest);
        setChoiceCount((count) => count + 1);
        onTownChange?.(chosen.place?.name ?? '');
    }

    /** Coordinates belong to one address, so a change by hand removes them. */
    function edit(change: Partial<AddressFieldValues>) {
        setAddress((current) => ({ ...current, ...change, latitude: '', longitude: '' }));
    }

    const ids = {
        find: `${idPrefix}-find`,
        venue: `${idPrefix}-venue`,
        street: `${idPrefix}-street`,
        postcode: `${idPrefix}-postcode`,
        place: `${idPrefix}-place`,
    };

    return (
        <div className="grid gap-6">
            <FormField
                id={ids.find}
                label="Find the address"
                hint={
                    previous && previous.length > 0
                        ? 'Choose an address you used before, or start typing a street or the name of a building. Your choice fills in the fields below.'
                        : 'Start typing a street or the name of a building. Your choice fills in the fields below.'
                }
            >
                <AddressPicker
                    id={ids.find}
                    describedBy={`${ids.find}-hint`}
                    previous={previous}
                    search={searchAddresses}
                    onChoose={choose}
                />
            </FormField>
            <input type="hidden" name="latitude" value={address.latitude} />
            <input type="hidden" name="longitude" value={address.longitude} />
            {address.venue === undefined ? null : (
                <FormField id={ids.venue} label="Venue (optional)" errors={errors.venue}>
                    <div className={inputShellClassName(Boolean(errors.venue))}>
                        <input
                            id={ids.venue}
                            name="venue"
                            type="text"
                            className="registration-input"
                            value={address.venue}
                            // The place on the map stays the same, whatever it is called.
                            onChange={(event) => setAddress((current) => ({ ...current, venue: event.target.value }))}
                            maxLength={VENUE_MAX_LENGTH}
                            autoComplete="off"
                            aria-invalid={Boolean(errors.venue)}
                            aria-describedby={describedBy(ids.venue, errors.venue)}
                        />
                    </div>
                </FormField>
            )}
            <FormField id={ids.street} label={streetLabel} hint={streetHint} errors={errors.address_street}>
                <div className={inputShellClassName(Boolean(errors.address_street))}>
                    <input
                        id={ids.street}
                        name="address_street"
                        type="text"
                        className="registration-input"
                        value={address.address_street}
                        onChange={(event) => edit({ address_street: event.target.value })}
                        maxLength={STREET_MAX_LENGTH}
                        autoComplete="address-line1"
                        aria-invalid={Boolean(errors.address_street)}
                        aria-describedby={describedBy(ids.street, errors.address_street, Boolean(streetHint))}
                    />
                </div>
            </FormField>
            <div className="grid items-start gap-6 sm:grid-cols-2">
                <FormField id={ids.postcode} label="Postcode (optional)" errors={errors.address_postcode}>
                    <div className={inputShellClassName(Boolean(errors.address_postcode))}>
                        <input
                            id={ids.postcode}
                            name="address_postcode"
                            type="text"
                            className="registration-input"
                            value={address.address_postcode}
                            onChange={(event) => edit({ address_postcode: event.target.value })}
                            maxLength={POSTCODE_MAX_LENGTH}
                            autoComplete="postal-code"
                            aria-invalid={Boolean(errors.address_postcode)}
                            aria-describedby={describedBy(ids.postcode, errors.address_postcode)}
                        />
                    </div>
                </FormField>
                <FormField
                    id={ids.place}
                    label="Town or city"
                    hint={isNearestTown ? 'We picked the nearest town in our list.' : townHint}
                    errors={errors.place_id}
                >
                    <PlacePicker
                        key={choiceCount}
                        id={ids.place}
                        initialId={address.place_id}
                        initialLabel={address.place_label}
                        hasError={Boolean(errors.place_id)}
                        describedBy={describedBy(ids.place, errors.place_id, true)}
                        search={searchPlaces}
                        onChange={({ id, label }) => {
                            setIsNearestTown(false);
                            edit({ place_id: id, place_label: label });
                            onTownChange?.(id ? townName(label) : '');
                        }}
                    />
                </FormField>
            </div>
        </div>
    );
}

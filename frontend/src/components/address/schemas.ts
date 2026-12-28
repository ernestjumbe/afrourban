import { z } from 'zod';

// Towns and addresses to choose from (client + server safe).

/** `PlaceSerializer`: a town or city from the standard list. */
export const PlaceSchema = z.object({
    id: z.number().int(),
    name: z.string(),
    /** Blank for places without one. */
    region: z.string(),
    country: z.string(),
});

export type Place = z.infer<typeof PlaceSchema>;

export const PlaceListSchema = z.object({ results: z.array(PlaceSchema) });

/** `Leeds, England, United Kingdom`. A city that is its own country is named once. */
export function placeLabel({ name, region, country }: Place): string {
    return [...new Set([name, region, country])].filter(Boolean).join(', ');
}

/** The name of the town in a `placeLabel`, such as "Lagos". */
export function townName(label: string): string {
    return label.split(',')[0]!.trim();
}

/** One choice in the town field. */
export type PlaceOption = { id: number; label: string };

/** What the town field gets back for the text typed so far. */
export type PlaceSearchResult = { ok: true; places: PlaceOption[] } | { ok: false };

/** `AddressSerializer`: an address to choose, ready to fill in a form. */
export const AddressSchema = z.object({
    /** Street, town, postcode and country in one line. */
    label: z.string(),
    venue: z.string().nullable(),
    street: z.string().nullable(),
    postcode: z.string().nullable(),
    state: z.string().nullable(),
    /** Null when no town in the list is near enough. */
    place: PlaceSchema.nullable(),
    /** The address is not in `place`: that is the nearest town in the list. */
    place_is_nearest: z.boolean(),
    latitude: z.number().nullable(),
    longitude: z.number().nullable(),
});

export type Address = z.infer<typeof AddressSchema>;

/** `AddressListSerializer`. `available` is false when addresses cannot be searched now, which is not an error. */
export const AddressListSchema = z.object({ available: z.boolean(), results: z.array(AddressSchema) });

export type AddressSearchResult = z.infer<typeof AddressListSchema>;

/** Mirror `Organization` in the API, and the location of an event. */
export const STREET_MAX_LENGTH = 200;
export const POSTCODE_MAX_LENGTH = 32;
export const VENUE_MAX_LENGTH = 200;

/** An address in one line, with the name of the venue first when it has one. */
export function addressText({ venue, label }: Address): string {
    return venue && !label.startsWith(venue) ? `${venue}, ${label}` : label;
}

/** Filled in by the address search, never typed. The map link works without it, so a bad one is dropped. */
const coordinate = (limit: number) =>
    z
        .string()
        .nullish()
        .transform((value) => (value ? Number(value) : null))
        .transform((value) => (value !== null && Math.abs(value) <= limit ? value : null));

export const LatitudeSchema = coordinate(90);
export const LongitudeSchema = coordinate(180);

type Coordinates = { latitude: number | null; longitude: number | null };

/** One without the other says nothing, and the API refuses it. */
export function bothCoordinates({ latitude, longitude }: Coordinates): Coordinates {
    return latitude === null || longitude === null ? { latitude: null, longitude: null } : { latitude, longitude };
}

/** What `AddressFields` shows and submits. The keys are the names of the fields. */
export type AddressFieldValues = {
    /** Only for forms that ask for it. */
    venue?: string;
    address_street: string;
    address_postcode: string;
    place_id: string;
    place_label: string;
    latitude: string;
    longitude: string;
};

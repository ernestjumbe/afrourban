'use server';

import { z } from 'zod';

import { djangoGet, djangoSend } from '@/lib/api/django-client';

import {
    AddressListSchema,
    placeLabel,
    PlaceListSchema,
    type AddressSearchResult,
    type PlaceSearchResult,
} from './schemas';

const PlaceSearchSchema = z.string().trim().min(2).max(100);
const AddressSearchSchema = z.string().trim().min(3).max(200);

/** Towns whose name starts with the text, for the town field. */
export async function searchPlaces(text: string): Promise<PlaceSearchResult> {
    const search = PlaceSearchSchema.safeParse(text);

    if (!search.success) {
        return { ok: true, places: [] };
    }

    const result = await djangoGet(`/places/?${new URLSearchParams({ search: search.data })}`, PlaceListSchema);

    return result.ok
        ? { ok: true, places: result.data.results.map((place) => ({ id: place.id, label: placeLabel(place) })) }
        : { ok: false };
}

/**
 * Addresses that match the text, in any country. Django asks the address
 * service, so the browser never does. Never log the text: it can be where
 * somebody lives. People can always enter an address by hand, so every failure
 * only means that search is not available.
 */
export async function searchAddresses(text: string): Promise<AddressSearchResult> {
    const search = AddressSearchSchema.safeParse(text);

    if (!search.success) {
        return { available: true, results: [] };
    }

    const result = await djangoSend('POST', '/places/addresses/', { search: search.data }, AddressListSchema);

    return result.ok ? result.data : { available: false, results: [] };
}

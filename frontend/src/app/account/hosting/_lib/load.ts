import { AddressListSchema, type Address } from '@/components/address/schemas';
import { djangoGet } from '@/lib/api/django-client';

import { OrganizationListSchema } from '../../brand-spaces/_lib/schemas';

/** Addresses from the account's events and Brand Spaces, latest first. Without them the form still works. */
export async function loadPreviousAddresses(): Promise<Address[]> {
    const result = await djangoGet('/events/addresses/', AddressListSchema);

    return result.ok ? result.data.results : [];
}

export type Business = { id: number; name: string };

/** Every business the account owns, from A to Z, or `null` when they could not all be loaded. */
export async function loadBusinesses(): Promise<Business[] | null> {
    const businesses: Business[] = [];

    for (let page = 1; ; page += 1) {
        const result = await djangoGet(`/organizations/?owner_scope=mine&page_size=100&page=${page}`, OrganizationListSchema);

        if (!result.ok) {
            return null;
        }

        businesses.push(...result.data.results.map(({ id, name }) => ({ id, name })));

        if (!result.data.next) {
            return businesses.sort((a, b) => a.name.localeCompare(b.name));
        }
    }
}

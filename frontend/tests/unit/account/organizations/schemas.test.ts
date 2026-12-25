import { describe, expect, it } from 'vitest';

import {
    ADDRESS_REQUIRED_MESSAGE,
    isOrganizationOwner,
    needsTown,
    organizationAddress,
    ORGANIZATION_TYPES,
    OrganizationInputSchema,
    organizationTypeLabel,
    parseOrganizationId,
    PLACE_REQUIRED_MESSAGE,
    placeLabel,
    type Organization,
} from '@/app/account/organizations/_lib/schemas';

const base = {
    name: '  Kente Cuts  ',
    description: 'Fades and braids.',
    organization_type: 'barber',
    place_id: '4',
    physical_address: '1 High Street',
};

describe('OrganizationInputSchema', () => {
    it('requires an address when the organization is not online-only', () => {
        const result = OrganizationInputSchema.safeParse({ ...base, is_online_only: '', physical_address: '   ' });

        expect(result.success).toBe(false);
        expect(result.error?.flatten().fieldErrors.physical_address).toEqual([ADDRESS_REQUIRED_MESSAGE]);
    });

    it.each(['', '0', 'Leeds', undefined])('requires a place from the list, not "%s"', (place_id) => {
        const result = OrganizationInputSchema.safeParse({ ...base, place_id, place_label: 'Leeds' });

        expect(result.error?.flatten().fieldErrors).toEqual({ place_id: [PLACE_REQUIRED_MESSAGE] });
    });

    it('sends the place as a number and never its label', () => {
        const data = OrganizationInputSchema.parse({ ...base, place_label: 'Leeds, England, United Kingdom' });

        expect(data.place_id).toBe(4);
        expect(data).not.toHaveProperty('place_label');
    });

    it('forces the address and place to null when the organization is online-only', () => {
        const result = OrganizationInputSchema.safeParse({ ...base, is_online_only: 'on' });

        expect(result.success).toBe(true);
        expect(result.data).toMatchObject({ is_online_only: true, physical_address: null, place_id: null });
        expect(OrganizationInputSchema.safeParse({ ...base, place_id: '', is_online_only: 'on' }).success).toBe(true);
    });

    it('keeps a trimmed address and name for physical organizations', () => {
        const result = OrganizationInputSchema.safeParse({ ...base, physical_address: ' 1 High Street ', is_online_only: null });

        expect(result.data).toMatchObject({ name: 'Kente Cuts', is_online_only: false, physical_address: '1 High Street' });
    });

    it('parses the checkbox: "on" is true, absent or empty is false', () => {
        expect(OrganizationInputSchema.parse({ ...base, is_online_only: 'on' }).is_online_only).toBe(true);
        expect(OrganizationInputSchema.parse({ ...base, is_online_only: '' }).is_online_only).toBe(false);
        expect(OrganizationInputSchema.parse({ ...base }).is_online_only).toBe(false);
    });

    it('takes optional contact details and adds https:// to a bare web address', () => {
        const details = { website_url: ' example.com/kente ', contact_email: 'hello@example.com', contact_phone: '+44 (0)20 7946 0000' };

        expect(OrganizationInputSchema.parse({ ...base, ...details })).toMatchObject({ ...details, website_url: 'https://example.com/kente' });
        expect(OrganizationInputSchema.parse({ ...base, website_url: ' ', contact_email: '' })).toMatchObject({
            website_url: null,
            contact_email: null,
            contact_phone: null,
        });
    });

    it.each([
        ['website_url', 'javascript:alert(1)'],
        ['website_url', 'ftp://example.com'],
        ['website_url', 'our site'],
        ['contact_email', 'hello'],
        ['contact_phone', 'call us'],
    ])('rejects %s "%s"', (field, value) => {
        const result = OrganizationInputSchema.safeParse({ ...base, [field]: value });

        expect(Object.keys(result.error?.flatten().fieldErrors ?? {})).toEqual([field]);
    });

    it('rejects unknown organization types', () => {
        const result = OrganizationInputSchema.safeParse({ ...base, organization_type: 'spaceship' });

        expect(result.error?.flatten().fieldErrors.organization_type).toEqual(['Choose an organization type.']);
    });

    it('requires name and description and limits the name to 255 characters', () => {
        const blank = OrganizationInputSchema.safeParse({ ...base, name: ' ', description: '' });
        const long = OrganizationInputSchema.safeParse({ ...base, name: 'a'.repeat(256) });

        expect(blank.error?.flatten().fieldErrors).toMatchObject({ name: ['Enter a name.'], description: ['Enter a description.'] });
        expect(long.success).toBe(false);
    });
});

describe('organization types', () => {
    it('mirrors the 10 backend choices with labels', () => {
        expect(ORGANIZATION_TYPES).toHaveLength(10);
        expect(ORGANIZATION_TYPES.map((type) => type.value)).toContain('hair_salon');
        expect(organizationTypeLabel('night_club')).toBe('Night Club');
        expect(organizationTypeLabel('unknown')).toBe('unknown');
    });
});

describe('ids and ownership', () => {
    it('accepts only positive integer ids', () => {
        expect(parseOrganizationId('12')).toBe(12);
        expect(parseOrganizationId(3)).toBe(3);
        expect(parseOrganizationId('0')).toBeNull();
        expect(parseOrganizationId('-1')).toBeNull();
        expect(parseOrganizationId('1.5')).toBeNull();
        expect(parseOrganizationId('abc')).toBeNull();
        expect(parseOrganizationId(undefined)).toBeNull();
    });

    it('compares the owner id with the session user id', () => {
        expect(isOrganizationOwner({ owner_id: 7 }, '7')).toBe(true);
        expect(isOrganizationOwner({ owner_id: 7 }, '8')).toBe(false);
        expect(isOrganizationOwner({ owner_id: 7 }, undefined)).toBe(false);
    });
});

describe('places', () => {
    const leeds = { id: 4, name: 'Leeds', region: 'England', country: 'United Kingdom' };
    const organization = { owner_id: 7, is_online_only: false, place: null, physical_address: '1 High Street\n LS1 4AP ' } as Organization;

    it('names a place without blanks or repeats', () => {
        expect(placeLabel(leeds)).toBe('Leeds, England, United Kingdom');
        expect(placeLabel({ ...leeds, region: '' })).toBe('Leeds, United Kingdom');
        expect(placeLabel({ id: 1, name: 'Singapore', region: '', country: 'Singapore' })).toBe('Singapore');
    });

    it('asks only the owner of a physical organization that has no town', () => {
        expect(needsTown(organization, '7')).toBe(true);
        expect(needsTown(organization, '8')).toBe(false);
        expect(needsTown(organization, undefined)).toBe(false);
        expect(needsTown({ ...organization, is_online_only: true }, '7')).toBe(false);
        expect(needsTown({ ...organization, place: leeds }, '7')).toBe(false);
        // An API release from before places does not say.
        expect(needsTown({ ...organization, place: undefined }, '7')).toBe(false);
    });

    it('adds the town to an address that does not name it', () => {
        expect(organizationAddress(organization)).toEqual(['1 High Street', 'LS1 4AP']);
        expect(organizationAddress({ ...organization, place: leeds })).toEqual(['1 High Street', 'LS1 4AP', 'Leeds, United Kingdom']);
        expect(organizationAddress({ ...organization, place: leeds, physical_address: '1 High Street, LEEDS' })).toEqual(['1 High Street, LEEDS']);
        expect(organizationAddress({ ...organization, is_online_only: true })).toEqual([]);
    });
});

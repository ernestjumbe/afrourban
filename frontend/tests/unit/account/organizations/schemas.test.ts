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
    type Organization,
    organizationFormValues,
} from '@/app/account/organizations/_lib/schemas';
import { placeLabel } from '@/components/address/schemas';

const base = {
    name: '  Kente Cuts  ',
    description: 'Fades and braids.',
    organization_type: 'barber',
    place_id: '4',
    address_street: '1 High Street',
};

describe('OrganizationInputSchema', () => {
    it('requires an address when the organization is not online-only', () => {
        const result = OrganizationInputSchema.safeParse({ ...base, is_online_only: '', address_street: '   ' });

        expect(result.success).toBe(false);
        expect(result.error?.flatten().fieldErrors.address_street).toEqual([ADDRESS_REQUIRED_MESSAGE]);
    });

    it('shows the errors of the address together with the others', () => {
        const result = OrganizationInputSchema.safeParse({ name: '', description: '', organization_type: '', is_online_only: '', contact_phone: 'x' });

        expect(Object.keys(result.error?.flatten().fieldErrors ?? {}).sort()).toEqual(
            ['address_street', 'contact_phone', 'description', 'name', 'organization_type', 'place_id'],
        );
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
        expect(result.data).toMatchObject({ is_online_only: true, address_street: null, address_postcode: null, latitude: null, longitude: null, place_id: null });
        expect(OrganizationInputSchema.safeParse({ ...base, place_id: '', is_online_only: 'on' }).success).toBe(true);
    });

    it('keeps a trimmed address and name for physical organizations', () => {
        const result = OrganizationInputSchema.safeParse({ ...base, address_street: ' 1 High Street ', address_postcode: ' ', is_online_only: null });

        expect(result.data).toMatchObject({ name: 'Kente Cuts', is_online_only: false, address_street: '1 High Street', address_postcode: null });
    });

    it.each([
        ['53.8', '-1.55', 53.8, -1.55],
        ['0', '0', 0, 0],
        ['', '', null, null],
        ['53.8', '', null, null],
        ['91', '0', null, null],
        ['north', '0', null, null],
    ])('sends both coordinates or neither: "%s", "%s"', (latitude, longitude, ...expected) => {
        const data = OrganizationInputSchema.parse({ ...base, latitude, longitude });

        expect([data.latitude, data.longitude]).toEqual(expected);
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

        expect(result.error?.flatten().fieldErrors.organization_type).toEqual(['Choose a type.']);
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

    it.each([
        ['12 Leeds Road', null, ['12 Leeds Road', 'Leeds, United Kingdom']],
        ['1 High Street', 'LS1 4AP', ['1 High Street', 'Leeds LS1 4AP, United Kingdom']],
        ['1 High Street, LS1 4AP Leeds', 'LS1 4AP', ['1 High Street, LS1 4AP Leeds']],
        ['1 High Street, Leeds', 'LS1 4AP', ['1 High Street, Leeds', 'LS1 4AP']],
        ['1 High Street, LS1 4AP', 'LS1 4AP', ['1 High Street, LS1 4AP', 'Leeds, United Kingdom']],
        ['1000 High Street', '1000', ['1000 High Street', 'Leeds 1000, United Kingdom']],
    ])('shows town and postcode once: %s, %s', (address_street, address_postcode, lines) => {
        const physical_address = [address_street, address_postcode].filter(Boolean).join('\n');

        expect(organizationAddress({ ...organization, place: leeds, physical_address, address_street, address_postcode })).toEqual(lines);
    });

    it('puts an address from before the street was separate in the street field, in one line', () => {
        expect(organizationFormValues(organization)).toMatchObject({ address_street: '1 High Street, LS1 4AP', address_postcode: '', latitude: '', longitude: '' });
        expect(organizationFormValues({ ...organization, physical_address: 'x'.repeat(300) }).address_street).toHaveLength(200);
        expect(
            organizationFormValues({ ...organization, address_street: '2 Low Street', address_postcode: 'LS2', latitude: 0, longitude: -1.5 }),
        ).toMatchObject({ address_street: '2 Low Street', address_postcode: 'LS2', latitude: '0', longitude: '-1.5' });
    });
});

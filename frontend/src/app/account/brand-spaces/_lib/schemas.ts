import { z } from 'zod';

import {
    bothCoordinates,
    LatitudeSchema,
    LongitudeSchema,
    PlaceSchema,
    placeLabel,
    POSTCODE_MAX_LENGTH,
    STREET_MAX_LENGTH,
} from '@/components/address/schemas';
import { optionalText, optionalTextUpTo, optionalWebLink } from '@/lib/forms/fields';
import { parseId } from '@/lib/parse-id';

// Organization form + API response schemas (client + server safe).

/** Mirrors `OrganizationType` in `backend/apps/organizations/models.py`. */
export const ORGANIZATION_TYPE_VALUES = [
    'restaurant',
    'barber',
    'hair_salon',
    'bar',
    'night_club',
    'event_organizer',
    'dance_crew',
    'online_community',
    'retail_store',
    'other',
] as const;

export type OrganizationTypeValue = (typeof ORGANIZATION_TYPE_VALUES)[number];

const ORGANIZATION_TYPE_LABELS: Record<OrganizationTypeValue, string> = {
    restaurant: 'Restaurant',
    barber: 'Barber',
    hair_salon: 'Hair Salon',
    bar: 'Bar',
    night_club: 'Night Club',
    event_organizer: 'Event Organizer',
    dance_crew: 'Dance Crew',
    online_community: 'Online Community',
    retail_store: 'Retail Store',
    other: 'Other',
};

export const ORGANIZATION_TYPES: readonly { value: OrganizationTypeValue; label: string }[] = ORGANIZATION_TYPE_VALUES.map(
    (value) => ({ value, label: ORGANIZATION_TYPE_LABELS[value] }),
);

function isOrganizationType(value: string): value is OrganizationTypeValue {
    return (ORGANIZATION_TYPE_VALUES as readonly string[]).includes(value);
}

/** Human label for an organization type; unknown values fall back to the raw value. */
export function organizationTypeLabel(value: string): string {
    return isOrganizationType(value) ? ORGANIZATION_TYPE_LABELS[value] : value;
}

export const NAME_MAX_LENGTH = 255;
export const WEBSITE_MAX_LENGTH = 300;
export const PHONE_MAX_LENGTH = 40;

export const ADDRESS_REQUIRED_MESSAGE = 'Enter a street and number, or mark the Brand Space as online only.';
export const PLACE_REQUIRED_MESSAGE = 'Choose your town or city from the list.';

/** FormData keys submitted by `OrganizationForm`. */
export const ORGANIZATION_FORM_FIELDS = [
    'name',
    'description',
    'organization_type',
    'is_online_only',
    'place_id',
    'place_label',
    'address_street',
    'address_postcode',
    'latitude',
    'longitude',
    'website_url',
    'contact_email',
    'contact_phone',
] as const;

export type OrganizationFormField = (typeof ORGANIZATION_FORM_FIELDS)[number];

/** A checkbox posts `'on'` when ticked and nothing when not. */
const CheckboxSchema = z.preprocess((value) => value === true || value === 'on' || value === 'true', z.boolean());

const ContactEmailSchema = optionalText.refine(
    (value) => value === null || z.string().email().max(254).safeParse(value).success,
    'Enter an email address, like name@example.com.',
);

/** Mirrors `Organization.contact_phone` in the API. */
const ContactPhoneSchema = optionalText.refine(
    (value) => value === null || (value.length <= PHONE_MAX_LENGTH && /^[+(]?[0-9][0-9 ().+-]{4,}$/.test(value)),
    'Enter a phone number, like +44 20 7946 0000.',
);

const DetailsSchema = z.object({
    name: z
        .string({ required_error: 'Enter a name.' })
        .trim()
        .min(1, 'Enter a name.')
        .max(NAME_MAX_LENGTH, `Use ${NAME_MAX_LENGTH} characters or fewer.`),
    description: z.string({ required_error: 'Enter a description.' }).trim().min(1, 'Enter a description.'),
    organization_type: z.enum(ORGANIZATION_TYPE_VALUES, {
        errorMap: () => ({ message: 'Choose a type.' }),
    }),
    website_url: optionalWebLink(WEBSITE_MAX_LENGTH),
    contact_email: ContactEmailSchema,
    contact_phone: ContactPhoneSchema,
});

/**
 * `place_id` and `address_street` are required when the organization is not
 * online-only and forced to `null` when it is (FR-15, mirroring
 * `Organization.clean`). The API takes an organization without a place; asking
 * for it is a rule of this form.
 */
const AddressSchema = z
    .object({
        is_online_only: CheckboxSchema,
        place_id: z.union([z.string(), z.number()]).nullish().transform((value) => parseId(value ?? undefined)),
        address_street: optionalTextUpTo(STREET_MAX_LENGTH),
        address_postcode: optionalTextUpTo(POSTCODE_MAX_LENGTH),
        latitude: LatitudeSchema,
        longitude: LongitudeSchema,
    })
    .superRefine((data, ctx) => {
        if (!data.is_online_only && !data.place_id) {
            ctx.addIssue({ code: z.ZodIssueCode.custom, path: ['place_id'], message: PLACE_REQUIRED_MESSAGE });
        }

        if (!data.is_online_only && !data.address_street) {
            ctx.addIssue({ code: z.ZodIssueCode.custom, path: ['address_street'], message: ADDRESS_REQUIRED_MESSAGE });
        }
    })
    .transform((data) => {
        if (data.is_online_only) {
            return { ...data, place_id: null, address_street: null, address_postcode: null, latitude: null, longitude: null };
        }

        return { ...data, ...bothCoordinates(data) };
    });

/** Create/edit input. The two parts are checked apart, so that all errors show at once: Zod skips `superRefine` after an error in its own object. */
export const OrganizationInputSchema = DetailsSchema.and(AddressSchema);

export type OrganizationInput = z.output<typeof OrganizationInputSchema>;

/** `OrganizationSummarySerializer` / `OrganizationDetailSerializer`. Lists leave out the contact details and the parts of the address. */
export const OrganizationSchema = z.object({
    id: z.number().int(),
    owner_id: z.number().int(),
    name: z.string(),
    description: z.string(),
    organization_type: z.string(),
    is_online_only: z.boolean(),
    physical_address: z.string().nullable(),
    address_street: z.string().nullish(),
    address_postcode: z.string().nullish(),
    /** Of the address that was chosen in the address search. */
    latitude: z.number().nullish(),
    longitude: z.number().nullish(),
    place: PlaceSchema.nullish(),
    website_url: z.string().nullish(),
    contact_email: z.string().nullish(),
    contact_phone: z.string().nullish(),
    logo_url: z.string().nullable(),
    cover_image_url: z.string().nullable(),
    /** Null for an image from before images were resized. */
    logo_small_url: z.string().nullish(),
    cover_image_small_url: z.string().nullish(),
    created_at: z.string(),
    updated_at: z.string(),
});

export type Organization = z.infer<typeof OrganizationSchema>;

/** `OrganizationPublicSerializer`: what anyone may see. */
export const OrganizationPublicSchema = OrganizationSchema.pick({
    id: true,
    name: true,
    description: true,
    organization_type: true,
});

/** `OrganizationListResponseSerializer` (page-number pagination envelope). */
export const OrganizationListSchema = z.object({
    count: z.number().int(),
    next: z.string().nullable(),
    previous: z.string().nullable(),
    results: z.array(OrganizationSchema),
});

export type OrganizationList = z.infer<typeof OrganizationListSchema>;

/** `OrganizationBrandingOutputSerializer` (logo/cover upload response). */
export const OrganizationBrandingSchema = z.object({
    asset_url: z.string(),
    message: z.string(),
});

export { parseId as parseOrganizationId } from '@/lib/parse-id';

/** FR-18: only the owner may edit, even when the viewer is staff. */
export function isOrganizationOwner(organization: Pick<Organization, 'owner_id'>, userId: string | undefined): boolean {
    return userId !== undefined && String(organization.owner_id) === userId;
}

/** FR-35: ask the owner for the town of an organization saved before towns were. */
export function needsTown(organization: Pick<Organization, 'owner_id' | 'is_online_only' | 'place'>, userId: string | undefined): boolean {
    return isOrganizationOwner(organization, userId) && !organization.is_online_only && organization.place === null;
}

/** A postcode or an abbreviation, such as `LS1 4AP` or `UK`: digits and capitals. */
const POSTCODE_LIKE = /^[\p{Lu}\d\s-]*$/u;

/**
 * Whether the owner wrote the town in the address: "1 High Street, Leeds" or
 * "LS1 4AP Leeds", but not "12 Leeds Road".
 */
function namesTown(lines: string[], town: string): boolean {
    const name = town.toLowerCase();

    return lines
        .flatMap((line) => line.split(','))
        .map((part) => part.trim())
        .some((part) => {
            const text = part.toLowerCase();

            return (
                (text.startsWith(name) && POSTCODE_LIKE.test(part.slice(name.length))) ||
                (text.endsWith(name) && POSTCODE_LIKE.test(part.slice(0, -name.length)))
            );
        });
}

/** The address a line at a time, ending with the town when the owner did not write it in the address. */
export function organizationAddress(organization: Organization): string[] {
    const { is_online_only, physical_address, address_street, address_postcode, place } = organization;

    if (is_online_only) {
        return [];
    }

    // Lists have only the whole address, and so do organizations from before the street was separate.
    const lines = (address_street || physical_address || '').split('\n').map((line) => line.trim()).filter(Boolean);
    const code = (address_street && address_postcode) || '';
    // The first part is the street, where a number that looks like the postcode is not one.
    const hasCode = (address_street ?? '').split(',').slice(1).some((part) => part.toLowerCase().includes(code.toLowerCase()));
    const postcode = hasCode ? '' : code;
    const town = place && !namesTown(lines, place.name) ? place : null;
    const last = [[town?.name, postcode].filter(Boolean).join(' '), town && town.country !== town.name ? town.country : ''];

    return [...lines, last.filter(Boolean).join(', ')].filter(Boolean);
}

/** FR-35: one line for the street field, also for an organization from before the street was separate. */
function streetLine({ address_street, physical_address }: Organization): string {
    const lines = (physical_address ?? '').split('\n').map((line) => line.trim()).filter(Boolean);

    return address_street || lines.map((line) => line.replace(/,$/, '')).join(', ').slice(0, STREET_MAX_LENGTH).trim();
}

/** Values the form shows; strings (checkbox as `'on'`/`''`) so they round-trip through FormData. */
export type OrganizationFormValues = Record<OrganizationFormField, string>;

export function organizationFormValues(organization?: Organization): OrganizationFormValues {
    return {
        name: organization?.name ?? '',
        description: organization?.description ?? '',
        organization_type: organization?.organization_type ?? '',
        is_online_only: organization?.is_online_only ? 'on' : '',
        place_id: organization?.place ? String(organization.place.id) : '',
        place_label: organization?.place ? placeLabel(organization.place) : '',
        address_street: organization ? streetLine(organization) : '',
        address_postcode: organization?.address_postcode ?? '',
        latitude: String(organization?.latitude ?? ''),
        longitude: String(organization?.longitude ?? ''),
        website_url: organization?.website_url ?? '',
        contact_email: organization?.contact_email ?? '',
        contact_phone: organization?.contact_phone ?? '',
    };
}

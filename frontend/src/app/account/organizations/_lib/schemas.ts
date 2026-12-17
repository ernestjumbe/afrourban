import { z } from 'zod';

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

export const ADDRESS_REQUIRED_MESSAGE = 'Enter an address, or mark the organization as online only.';

/** FormData keys submitted by `OrganizationForm`. */
export const ORGANIZATION_FORM_FIELDS = [
    'name',
    'description',
    'organization_type',
    'is_online_only',
    'physical_address',
] as const;

export type OrganizationFormField = (typeof ORGANIZATION_FORM_FIELDS)[number];

/** A checkbox posts `'on'` when ticked and nothing when not. */
const CheckboxSchema = z.preprocess((value) => value === true || value === 'on' || value === 'true', z.boolean());

/**
 * Create/edit input. `physical_address` is required when the organization is
 * not online-only and forced to `null` when it is (FR-15, mirroring
 * `Organization.clean`).
 */
export const OrganizationInputSchema = z
    .object({
        name: z
            .string({ required_error: 'Enter a name.' })
            .trim()
            .min(1, 'Enter a name.')
            .max(NAME_MAX_LENGTH, `Use ${NAME_MAX_LENGTH} characters or fewer.`),
        description: z.string({ required_error: 'Enter a description.' }).trim().min(1, 'Enter a description.'),
        organization_type: z.enum(ORGANIZATION_TYPE_VALUES, {
            errorMap: () => ({ message: 'Choose an organization type.' }),
        }),
        is_online_only: CheckboxSchema,
        physical_address: z.string().trim().nullish(),
    })
    .superRefine((data, ctx) => {
        if (!data.is_online_only && !data.physical_address) {
            ctx.addIssue({ code: z.ZodIssueCode.custom, path: ['physical_address'], message: ADDRESS_REQUIRED_MESSAGE });
        }
    })
    .transform((data) => ({
        ...data,
        physical_address: data.is_online_only ? null : (data.physical_address ?? null),
    }));

export type OrganizationInput = z.output<typeof OrganizationInputSchema>;

/** `OrganizationSummarySerializer` / `OrganizationDetailSerializer`. */
export const OrganizationSchema = z.object({
    id: z.number().int(),
    owner_id: z.number().int(),
    name: z.string(),
    description: z.string(),
    organization_type: z.string(),
    is_online_only: z.boolean(),
    physical_address: z.string().nullable(),
    logo_url: z.string().nullable(),
    cover_image_url: z.string().nullable(),
    created_at: z.string(),
    updated_at: z.string(),
});

export type Organization = z.infer<typeof OrganizationSchema>;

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

/** Parse a route/action id; only positive safe integers are accepted. */
export function parseOrganizationId(value: unknown): number | null {
    const text = typeof value === 'number' ? String(value) : value;

    if (typeof text !== 'string' || !/^\d+$/.test(text)) {
        return null;
    }

    const id = Number(text);

    return Number.isSafeInteger(id) && id > 0 ? id : null;
}

/** FR-18: only the owner may edit, even when the viewer is staff. */
export function isOrganizationOwner(organization: Pick<Organization, 'owner_id'>, userId: string | undefined): boolean {
    return userId !== undefined && String(organization.owner_id) === userId;
}

/** Values the form shows; strings (checkbox as `'on'`/`''`) so they round-trip through FormData. */
export type OrganizationFormValues = Record<OrganizationFormField, string>;

export function organizationFormValues(organization?: Organization): OrganizationFormValues {
    return {
        name: organization?.name ?? '',
        description: organization?.description ?? '',
        organization_type: organization?.organization_type ?? '',
        is_online_only: organization?.is_online_only ? 'on' : '',
        physical_address: organization?.physical_address ?? '',
    };
}

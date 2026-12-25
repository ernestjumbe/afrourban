'use server';

import { revalidatePath } from 'next/cache';
import { redirect } from 'next/navigation';
import { z } from 'zod';

import { auth } from '@/auth';
import { djangoGet, djangoSend, type ApiFailure } from '@/lib/api/django-client';
import { formDataToStrings, formError, formSuccess, zodFieldErrors, type FormState } from '@/lib/forms/form-state';
import { ImageFileSchema, IMAGE_REQUIRED_MESSAGE } from '@/lib/forms/image-file';

import {
    isOrganizationOwner,
    ORGANIZATION_FORM_FIELDS,
    OrganizationBrandingSchema,
    OrganizationInputSchema,
    OrganizationSchema,
    parseOrganizationId,
    placeLabel,
    PlaceListSchema,
    type OrganizationFormValues,
} from './_lib/schemas';
import type { OrganizationFormState, PlaceSearchResult } from './_lib/types';

/**
 * Organization Server Actions. They run on the Next.js server (BFF) and call
 * Django with the signed-in user's token; the browser never talks to Django.
 *
 * Django lets the owner or staff mutate an organization, but this area is for
 * owners only (FR-18), so every mutation of an existing organization first
 * re-checks ownership against the session.
 */

const LIST_PATH = '/account/organizations';
const VALIDATION_MESSAGE = 'Please check the highlighted fields.';
const NOT_FOUND_MESSAGE = 'This organization could not be found.';
const NOT_OWNER_MESSAGE = 'Only the owner can change this organization.';

type Asset = { field: 'logo' | 'cover_image'; path: 'logo' | 'cover'; label: string };

const LOGO: Asset = { field: 'logo', path: 'logo', label: 'Logo' };
const COVER: Asset = { field: 'cover_image', path: 'cover', label: 'Cover image' };

function editPath(id: number): string {
    return `${LIST_PATH}/${id}/edit`;
}

function revalidateOrganization(id: number): void {
    revalidatePath(LIST_PATH);
    revalidatePath(editPath(id));
}

function apiError(result: ApiFailure): FormState {
    if (result.status === 404) {
        return formError(NOT_FOUND_MESSAGE);
    }

    if (result.status === 403) {
        return formError(NOT_OWNER_MESSAGE);
    }

    return Object.keys(result.fieldErrors).length > 0 ? formError(result.message, result.fieldErrors) : formError(result.message);
}

function readFormValues(formData: FormData): OrganizationFormValues {
    const values = formDataToStrings(formData, ORGANIZATION_FORM_FIELDS);

    return {
        name: values.name ?? '',
        description: values.description ?? '',
        organization_type: values.organization_type ?? '',
        // Normalise the checkbox: present ('on') or absent.
        is_online_only: values.is_online_only ? 'on' : '',
        place_id: values.place_id ?? '',
        place_label: values.place_label ?? '',
        physical_address: values.physical_address ?? '',
        website_url: values.website_url ?? '',
        contact_email: values.contact_email ?? '',
        contact_phone: values.contact_phone ?? '',
    };
}

function parseInput(values: OrganizationFormValues) {
    return OrganizationInputSchema.safeParse(values);
}

/** Null when the signed-in user owns organization `id`, otherwise the error to show. */
async function ownershipError(id: number): Promise<FormState | null> {
    const session = await auth();
    const result = await djangoGet(`/organizations/${id}/`, OrganizationSchema);

    if (!result.ok) {
        return apiError(result);
    }

    return isOrganizationOwner(result.data, session?.user?.id) ? null : formError(NOT_OWNER_MESSAGE);
}

const PlaceSearchSchema = z.string().trim().min(2).max(100);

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

/** Create an organization, then open its edit page so the owner can add images (FR-17). */
export async function createOrganization(_prev: OrganizationFormState, formData: FormData): Promise<OrganizationFormState> {
    const values = readFormValues(formData);
    const parsed = parseInput(values);

    if (!parsed.success) {
        return { ...formError(VALIDATION_MESSAGE, zodFieldErrors(parsed.error)), values };
    }

    const result = await djangoSend('POST', '/organizations/', parsed.data, OrganizationSchema);

    if (!result.ok) {
        return { ...apiError(result), values };
    }

    revalidateOrganization(result.data.id);
    // redirect() throws; it must stay outside any try/catch.
    redirect(`${editPath(result.data.id)}?created=1`);
}

/** PATCH every form field of an organization the user owns. Bind `id` first. */
export async function updateOrganization(
    id: number,
    _prev: OrganizationFormState,
    formData: FormData,
): Promise<OrganizationFormState> {
    const organizationId = parseOrganizationId(id);

    if (organizationId === null) {
        return formError(NOT_FOUND_MESSAGE);
    }

    const values = readFormValues(formData);
    const parsed = parseInput(values);

    if (!parsed.success) {
        return { ...formError(VALIDATION_MESSAGE, zodFieldErrors(parsed.error)), values };
    }

    const denied = await ownershipError(organizationId);

    if (denied) {
        return { ...denied, values };
    }

    const result = await djangoSend('PATCH', `/organizations/${organizationId}/`, parsed.data, OrganizationSchema);

    if (!result.ok) {
        return { ...apiError(result), values };
    }

    revalidateOrganization(organizationId);

    return { ...formSuccess('Organization saved.'), values };
}

async function uploadAsset(asset: Asset, id: number, formData: FormData): Promise<FormState> {
    const organizationId = parseOrganizationId(id);

    if (organizationId === null) {
        return formError(NOT_FOUND_MESSAGE);
    }

    const file = ImageFileSchema.safeParse(formData.get(asset.field));

    if (!file.success) {
        const message = file.error.issues[0]?.message ?? IMAGE_REQUIRED_MESSAGE;

        return formError(message, { [asset.field]: [message] });
    }

    const denied = await ownershipError(organizationId);

    if (denied) {
        return denied;
    }

    const body = new FormData();
    body.append(asset.field, file.data);

    const result = await djangoSend(
        'POST',
        `/organizations/${organizationId}/${asset.path}/`,
        body,
        OrganizationBrandingSchema,
    );

    if (!result.ok) {
        return apiError(result);
    }

    revalidateOrganization(organizationId);

    return formSuccess(`${asset.label} updated.`);
}

async function removeAsset(asset: Asset, id: number): Promise<FormState> {
    const organizationId = parseOrganizationId(id);

    if (organizationId === null) {
        return formError(NOT_FOUND_MESSAGE);
    }

    const denied = await ownershipError(organizationId);

    if (denied) {
        return denied;
    }

    const result = await djangoSend('DELETE', `/organizations/${organizationId}/${asset.path}/`, null);

    if (!result.ok) {
        return apiError(result);
    }

    revalidateOrganization(organizationId);

    return formSuccess(`${asset.label} removed.`);
}

/** Upload or replace the logo (FormData key `logo`). Bind `id` first. */
export async function uploadLogo(id: number, formData: FormData): Promise<FormState> {
    return uploadAsset(LOGO, id, formData);
}

/** Remove the logo. Bind `id` first. */
export async function removeLogo(id: number): Promise<FormState> {
    return removeAsset(LOGO, id);
}

/** Upload or replace the cover image (FormData key `cover_image`). Bind `id` first. */
export async function uploadCover(id: number, formData: FormData): Promise<FormState> {
    return uploadAsset(COVER, id, formData);
}

/** Remove the cover image. Bind `id` first. */
export async function removeCover(id: number): Promise<FormState> {
    return removeAsset(COVER, id);
}

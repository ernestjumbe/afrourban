'use server';

import { revalidatePath } from 'next/cache';
import { redirect } from 'next/navigation';

import { EventSchema, type EventItem } from '@/app/events/_lib/schemas';
import { djangoGet, djangoSend, type ApiFailure } from '@/lib/api/django-client';
import { formDataToStrings, formError, formSuccess, type FormState } from '@/lib/forms/form-state';
import { ImageFileSchema, IMAGE_REQUIRED_MESSAGE } from '@/lib/forms/image-file';
import { parseId } from '@/lib/parse-id';

import {
    EVENT_FORM_FIELDS,
    EventCoverSchema,
    eventFieldErrors,
    eventFormValues,
    isEventFormField,
    parseEventForm,
    type EventFormState,
    type EventFormValues,
    type EventInput,
} from './_lib/schemas';

/**
 * Event Server Actions. They run on the Next.js server (BFF) and call Django
 * with the signed-in user's token.
 *
 * Django lets staff change any event, but this area is for hosts only (FR-19),
 * so every change of an existing event first asks Django whose it is.
 */

const LIST_PATH = '/account/hosting';
const VALIDATION_MESSAGE = 'Please check the highlighted fields.';
const NOT_FOUND_MESSAGE = 'This event could not be found.';
const NOT_OWNER_MESSAGE = 'Only the host can change this event.';
const NOT_YOUR_BUSINESS_MESSAGE = 'You can only host for yourself or for a business you own.';

function editPath(id: number): string {
    return `${LIST_PATH}/${id}/edit`;
}

function revalidateEvent(id: number): void {
    revalidatePath(LIST_PATH);
    revalidatePath(editPath(id));
    revalidatePath(`/events/${id}`);
}

function apiError(result: ApiFailure): FormState {
    if (result.status === 404) {
        return formError(NOT_FOUND_MESSAGE);
    }

    if (result.status === 403) {
        return formError(NOT_OWNER_MESSAGE);
    }

    const errors = eventFieldErrors(result.fieldErrors);
    // Without a field to stand under, an error would not be seen.
    const elsewhere = Object.entries(errors).find(([name]) => !isEventFormField(name));

    return formError(elsewhere?.[1][0] ?? result.message, errors);
}

function readFormValues(formData: FormData): EventFormValues {
    return formDataToStrings(formData, EVENT_FORM_FIELDS) as EventFormValues;
}

/** The event when it is the caller's, otherwise the error to show. */
async function ownEvent(id: number): Promise<{ event: EventItem } | { error: FormState }> {
    const result = await djangoGet(`/events/${id}/`, EventSchema);

    if (!result.ok) {
        return { error: apiError(result) };
    }

    return result.data.is_mine ? { event: result.data } : { error: formError(NOT_OWNER_MESSAGE) };
}

/** Create an event, then open its edit page so that the host can add a cover image (FR-18). */
export async function createEvent(_prev: EventFormState, formData: FormData): Promise<EventFormState> {
    const values = readFormValues(formData);
    const parsed = parseEventForm(values);
    const host = parseId(values.host);

    if (!parsed.ok) {
        return { ...formError(VALIDATION_MESSAGE, parsed.fieldErrors), values };
    }

    if (values.host && host === null) {
        return { ...formError(VALIDATION_MESSAGE, { host: [NOT_YOUR_BUSINESS_MESSAGE] }), values };
    }

    const result = await djangoSend('POST', '/events/', { ...parsed.input, organization_id: host }, EventSchema);

    if (!result.ok) {
        const error =
            result.status === 403 ? formError(VALIDATION_MESSAGE, { host: [NOT_YOUR_BUSINESS_MESSAGE] }) : apiError(result);

        return { ...error, values };
    }

    revalidateEvent(result.data.id);
    // redirect() throws; it must stay outside any try/catch.
    redirect(`${editPath(result.data.id)}?created=1`);
}

/**
 * Only what really changes. Sending the rest again could change it, and that
 * would tell everyone who bookmarked the event about a change nobody made.
 */
function changesOf(event: EventItem, { start_local, end_local, ...input }: EventInput) {
    const saved = eventFormValues(event);
    const isSamePlace = input.location.type === 'physical' && input.location.place_id === event.location.place?.id;
    const isSameZone = isSamePlace || (event.location.type === 'web' && 'timezone' in input && input.timezone === event.timezone);
    // When the clocks go back, a time occurs twice, and the form cannot say which one it is.
    const keepsTimes = isSameZone && start_local === saved.start_local && end_local === saved.end_local;

    return {
        ...input,
        // The form does not show the state. Without it, Django takes that of the town.
        location: isSamePlace ? { ...input.location, state: event.location.state } : input.location,
        // The clock time stays as entered when the time zone changes (FR-26).
        ...(keepsTimes ? {} : { start_local, end_local }),
    };
}

/** Change every field of an event except its host. Bind `id` first. */
export async function updateEvent(id: number, _prev: EventFormState, formData: FormData): Promise<EventFormState> {
    const eventId = parseId(id);

    if (eventId === null) {
        return formError(NOT_FOUND_MESSAGE);
    }

    const values = readFormValues(formData);
    const parsed = parseEventForm(values);

    if (!parsed.ok) {
        return { ...formError(VALIDATION_MESSAGE, parsed.fieldErrors), values };
    }

    const own = await ownEvent(eventId);

    if ('error' in own) {
        return { ...own.error, values };
    }

    const result = await djangoSend('PATCH', `/events/${eventId}/`, changesOf(own.event, parsed.input), EventSchema);

    if (!result.ok) {
        return { ...apiError(result), values };
    }

    revalidateEvent(eventId);

    return { ...formSuccess('Event saved.'), values };
}

/** Upload or replace the cover image (FormData key `cover_image`). Bind `id` first. */
export async function uploadCover(id: number, formData: FormData): Promise<FormState> {
    const eventId = parseId(id);

    if (eventId === null) {
        return formError(NOT_FOUND_MESSAGE);
    }

    const file = ImageFileSchema.safeParse(formData.get('cover_image'));

    if (!file.success) {
        const message = file.error.issues[0]?.message ?? IMAGE_REQUIRED_MESSAGE;

        return formError(message, { cover_image: [message] });
    }

    const own = await ownEvent(eventId);

    if ('error' in own) {
        return own.error;
    }

    const body = new FormData();
    body.append('cover_image', file.data);

    const result = await djangoSend('POST', `/events/${eventId}/cover/`, body, EventCoverSchema);

    if (!result.ok) {
        return apiError(result);
    }

    revalidateEvent(eventId);

    return formSuccess('Cover image updated.');
}

/** Remove the cover image. Bind `id` first. */
export async function removeCover(id: number): Promise<FormState> {
    const eventId = parseId(id);

    if (eventId === null) {
        return formError(NOT_FOUND_MESSAGE);
    }

    const own = await ownEvent(eventId);

    if ('error' in own) {
        return own.error;
    }

    const result = await djangoSend('DELETE', `/events/${eventId}/cover/`, null);

    if (!result.ok) {
        return apiError(result);
    }

    revalidateEvent(eventId);

    return formSuccess('Cover image removed.');
}

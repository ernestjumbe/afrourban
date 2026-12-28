import { z } from 'zod';

import { localDateTime } from '@/app/events/_lib/format';
import { CATEGORIES, type EventItem } from '@/app/events/_lib/schemas';
import {
    bothCoordinates,
    LatitudeSchema,
    LongitudeSchema,
    placeLabel,
    POSTCODE_MAX_LENGTH,
    STREET_MAX_LENGTH,
    VENUE_MAX_LENGTH,
} from '@/components/address/schemas';
import { optionalTextUpTo, optionalWebLink } from '@/lib/forms/fields';
import { zodFieldErrors, type FormState } from '@/lib/forms/form-state';
import { parseId } from '@/lib/parse-id';

// Event form (client + server safe).

/** Mirror `Event` in the API. */
export const TITLE_MAX_LENGTH = 255;
export const DESCRIPTION_MAX_LENGTH = 1000;
export const LINK_MAX_LENGTH = 500;

/** FormData keys submitted by `EventForm`. */
export const EVENT_FORM_FIELDS = [
    'host',
    'title',
    'description',
    'category',
    'location_type',
    'venue',
    'address_street',
    'address_postcode',
    'place_id',
    'place_label',
    'latitude',
    'longitude',
    'web_url',
    'timezone',
    'start_local',
    'end_local',
    'tickets_url',
] as const;

export type EventFormField = (typeof EVENT_FORM_FIELDS)[number];

/** Strings, so that they survive a round trip through FormData. An empty `host` is the person. */
export type EventFormValues = Record<EventFormField, string>;

/** `values` is what was submitted, so that it is still there after an error. */
export type EventFormState = FormState & { values?: EventFormValues };

const LOCAL_TIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/;

const localTime = (message: string) => z.string({ required_error: message }).regex(LOCAL_TIME, message);

/** What every event has. */
const DetailsSchema = z.object({
    title: z.string().trim().min(1, 'Enter a title.').max(TITLE_MAX_LENGTH, `Use ${TITLE_MAX_LENGTH} characters or fewer.`),
    description: z
        .string()
        // A form sends two characters for each new line, and the field counts one.
        .transform((value) => value.replaceAll('\r\n', '\n').trim())
        .pipe(
            z
                .string()
                .min(1, 'Enter a description.')
                .max(DESCRIPTION_MAX_LENGTH, `Use ${DESCRIPTION_MAX_LENGTH} characters or fewer.`),
        ),
    category: z.string().refine((value) => CATEGORIES.some(([category]) => category === value), 'Choose a kind of event.'),
    start_local: z.string().regex(LOCAL_TIME, 'Enter the day and time that the event starts.'),
    end_local: z.string().regex(LOCAL_TIME, 'Enter the day and time that the event ends.'),
    tickets_url: optionalWebLink(LINK_MAX_LENGTH),
});

const OnlineSchema = z
    .object({
        web_url: optionalWebLink(LINK_MAX_LENGTH).refine(
            (value): value is string => value !== null,
            'Enter the link where people join.',
        ),
        timezone: z.string().min(1, 'Choose a time zone.'),
    })
    .transform(({ web_url, timezone }) => ({ location: { type: 'web' as const, web_url }, timezone }));

/** Without a time zone: an event at a place always has that of its town. */
const AtPlaceSchema = z
    .object({
        venue: optionalTextUpTo(VENUE_MAX_LENGTH),
        address_street: optionalTextUpTo(STREET_MAX_LENGTH),
        address_postcode: optionalTextUpTo(POSTCODE_MAX_LENGTH),
        place_id: z
            .string()
            .transform((value) => parseId(value))
            .refine((value): value is number => value !== null, 'Choose the town or city from the list.'),
        latitude: LatitudeSchema,
        longitude: LongitudeSchema,
    })
    .transform(({ venue, address_street: street, address_postcode: postcode, place_id, ...point }) => ({
        location: { type: 'physical' as const, place_id, venue, street, postcode, ...bothCoordinates(point) },
    }));

/** What `POST /events/` takes, without the host, which cannot change later. */
export type EventInput = z.output<typeof DetailsSchema> & (z.output<typeof OnlineSchema> | z.output<typeof AtPlaceSchema>);

type ParsedEvent = { ok: true; input: EventInput } | { ok: false; fieldErrors: Record<string, string[]> };

/** Check the form. Every part is checked, so that all errors show at once. */
export function parseEventForm(values: EventFormValues): ParsedEvent {
    const isOnline = values.location_type === 'web';
    const details = DetailsSchema.safeParse(values);
    const where = (isOnline ? OnlineSchema : AtPlaceSchema).safeParse(values);
    const { start_local: start, end_local: end } = values;
    const fieldErrors = {
        ...(details.success ? {} : zodFieldErrors(details.error)),
        ...(where.success ? {} : zodFieldErrors(where.error)),
        // Both are the clock at the event. Django compares the exact moments.
        ...(LOCAL_TIME.test(start) && LOCAL_TIME.test(end) && end <= start
            ? { end_local: ['The end must be after the start.'] }
            : {}),
    };

    if (!details.success || !where.success || Object.keys(fieldErrors).length > 0) {
        return { ok: false, fieldErrors };
    }

    return { ok: true, input: { ...details.data, ...where.data } };
}

/** What the form shows for a saved event, or for a new one. */
export function eventFormValues(event?: EventItem): EventFormValues {
    const location = event?.location;

    return {
        host: String(event?.organization_id ?? ''),
        title: event?.title ?? '',
        description: event?.description ?? '',
        category: event?.category ?? '',
        location_type: location?.type ?? 'physical',
        venue: location?.venue ?? '',
        address_street: location?.street ?? '',
        address_postcode: location?.postcode ?? '',
        place_id: String(location?.place?.id ?? ''),
        place_label: location?.place ? placeLabel(location.place) : '',
        latitude: String(location?.latitude ?? ''),
        longitude: String(location?.longitude ?? ''),
        web_url: location?.web_url ?? '',
        // For a new event the form fills in that of the browser.
        timezone: event?.timezone ?? '',
        start_local: event ? localDateTime(event.start_at, event.timezone) : '',
        end_local: event ? localDateTime(event.end_at, event.timezone) : '',
        tickets_url: event?.tickets_url ?? '',
    };
}

/** The form's names for the fields of the API, without `location.` and `location_` in front. */
const FORM_FIELDS: Record<string, EventFormField> = {
    organization_id: 'host',
    type: 'location_type',
    street: 'address_street',
    postcode: 'address_postcode',
    city: 'place_id',
    state: 'place_id',
    country: 'place_id',
    place: 'place_id',
    start_at: 'start_local',
    end_at: 'end_local',
};

/** Put each error of the API under the form's field for it. */
export function eventFieldErrors(errors: Record<string, string[]>): Record<string, string[]> {
    const result: Record<string, string[]> = {};

    for (const [name, messages] of Object.entries(errors)) {
        const short = name.replace(/^location[._]/, '');
        const field = FORM_FIELDS[short] ?? short;

        result[field] = [...(result[field] ?? []), ...messages];
    }

    return result;
}

/** Whether the form has a field with this name. */
export function isEventFormField(name: string): name is EventFormField {
    return (EVENT_FORM_FIELDS as readonly string[]).includes(name);
}

/** `EventCoverOutputSerializer`. */
export const EventCoverSchema = z.object({ asset_url: z.string(), message: z.string() });

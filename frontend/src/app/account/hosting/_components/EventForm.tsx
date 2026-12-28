'use client';

import { useActionState, useState, useSyncExternalStore, type ReactNode } from 'react';

import { clockName } from '@/app/events/_lib/format';
import { CATEGORIES } from '@/app/events/_lib/schemas';
import { describedBy, FormField, FormMessage, inputShellClassName, SubmitButton } from '@/components/account';
import { useFormResult } from '@/components/account/use-form-result';
import { AddressFields } from '@/components/address/AddressFields';
import { townName, type Address, type AddressSearchResult, type PlaceSearchResult } from '@/components/address/schemas';

import {
    DESCRIPTION_MAX_LENGTH,
    LINK_MAX_LENGTH,
    TITLE_MAX_LENGTH,
    type EventFormState,
    type EventFormValues,
} from '../_lib/schemas';
import { groupTimeZones } from '../_lib/time-zones';

type EventFormProps = {
    mode: 'create' | 'edit';
    /** `createEvent`, or `updateEvent` bound to the event id. */
    action: (prev: EventFormState, formData: FormData) => Promise<EventFormState>;
    /** Who can host a new event besides the person: the businesses they own. */
    businesses?: { id: number; name: string }[];
    /** Who hosts a saved event. It cannot be changed. */
    hostName?: string;
    /** Addresses the account used before. */
    previousAddresses: Address[];
    searchPlaces: (text: string) => Promise<PlaceSearchResult>;
    searchAddresses: (text: string) => Promise<AddressSearchResult>;
    /** From `timeZones()`, on the server. */
    timeZones: string[];
    initialValues: EventFormValues;
};

const initialState: EventFormState = { status: 'idle' };

const noChanges = () => () => {};

function readBrowserZone(): string {
    const { timeZone } = new Intl.DateTimeFormat().resolvedOptions();

    // Some browsers have only `Etc/Unknown` to say.
    return timeZone?.includes('/') && !timeZone.startsWith('Etc/') ? timeZone : 'UTC';
}

/** Fields that belong together, under a heading. A long form is easier to look through in parts. */
function FormGroup({ id, title, children }: { id: string; title: string; children: ReactNode }) {
    return (
        <div role="group" aria-labelledby={id} className="form-group">
            <h3 id={id} className="form-group__title">
                {title}
            </h3>
            {children}
        </div>
    );
}

/**
 * Shared create/edit event form.
 *
 * `'use client'` boundary: `useActionState` for the Server Action result, and
 * local state for the choice between a place and online. The action echoes the
 * submitted `values`, which feed `defaultValue` so that input survives React's
 * form reset after an action.
 */
export function EventForm({
    mode,
    action,
    businesses = [],
    hostName,
    previousAddresses,
    searchPlaces,
    searchAddresses,
    timeZones,
    initialValues,
}: EventFormProps) {
    const [state, formAction] = useActionState(action, initialState);
    const form = useFormResult(state);
    const values = state.values ?? initialValues;
    const errors = state.fieldErrors ?? {};

    const [locationType, setLocationType] = useState(values.location_type);
    // The times are by the clock of this town.
    const [town, setTown] = useState(values.place_id ? townName(values.place_label) : '');
    // Only the browser knows it, so it is filled in after the page has loaded.
    const browserZone = useSyncExternalStore(noChanges, readBrowserZone, () => 'UTC');
    const [chosenZone, setChosenZone] = useState(values.timezone);
    const timezone = chosenZone || browserZone;
    // React sets a <select> or radio button back to its first value after an action. A new key gives it the last one.
    const [submissionCount, setSubmissionCount] = useState(0);
    const [syncedState, setSyncedState] = useState(state);

    if (state !== syncedState) {
        setSyncedState(state);
        setSubmissionCount((count) => count + 1);
    }

    const isOnline = locationType === 'web';
    // A browser, or a saved event, can use a name that the server's list does not have.
    const zoneGroups = groupTimeZones(timeZones.includes(timezone) ? timeZones : [...timeZones, timezone]);
    const placeClock = town ? `Local time in ${town}.` : 'The time at the venue.';
    const whoseClock = isOnline ? `In ${clockName(timezone, true)}.` : placeClock;

    const idPrefix = `event-${mode}`;
    const id = (name: string) => `${idPrefix}-${name}`;

    return (
        <form ref={form} action={formAction} className="grid gap-8" noValidate>
            <FormGroup id={id('what')} title="What is it?">
                {hostName ? (
                    <p className="m-0">
                        <span className="registration-field__label">Host: </span>
                        {hostName}
                    </p>
                ) : null}
                {businesses.length > 0 ? (
                    <FormField id={id('host')} label="Host" hint="This cannot be changed later." errors={errors.host}>
                        <div className={inputShellClassName(Boolean(errors.host))}>
                            <select
                                key={submissionCount}
                                id={id('host')}
                                name="host"
                                className="registration-input cursor-pointer"
                                defaultValue={values.host}
                                aria-invalid={Boolean(errors.host)}
                                aria-describedby={describedBy(id('host'), errors.host, true)}
                            >
                                <option value="">Yourself</option>
                                {businesses.map((business) => (
                                    <option key={business.id} value={business.id}>
                                        {business.name}
                                    </option>
                                ))}
                            </select>
                        </div>
                    </FormField>
                ) : null}

                <FormField id={id('title')} label="Title" errors={errors.title}>
                    <div className={inputShellClassName(Boolean(errors.title))}>
                        <input
                            id={id('title')}
                            name="title"
                            type="text"
                            className="registration-input"
                            defaultValue={values.title}
                            maxLength={TITLE_MAX_LENGTH}
                            autoComplete="off"
                            aria-invalid={Boolean(errors.title)}
                            aria-describedby={describedBy(id('title'), errors.title)}
                        />
                    </div>
                </FormField>

                <FormField
                    id={id('description')}
                    label="Description"
                    hint={`Up to ${DESCRIPTION_MAX_LENGTH.toLocaleString('en-GB')} characters.`}
                    errors={errors.description}
                >
                    <div className={inputShellClassName(Boolean(errors.description), 'items-stretch')}>
                        <textarea
                            id={id('description')}
                            name="description"
                            rows={5}
                            className="registration-input min-h-[7.5rem] resize-y"
                            defaultValue={values.description}
                            maxLength={DESCRIPTION_MAX_LENGTH}
                            aria-invalid={Boolean(errors.description)}
                            aria-describedby={describedBy(id('description'), errors.description, true)}
                        />
                    </div>
                </FormField>

                <FormField id={id('category')} label="Kind of event" errors={errors.category}>
                    <div className={inputShellClassName(Boolean(errors.category))}>
                        <select
                            key={submissionCount}
                            id={id('category')}
                            name="category"
                            className="registration-input cursor-pointer"
                            defaultValue={values.category}
                            aria-invalid={Boolean(errors.category)}
                            aria-describedby={describedBy(id('category'), errors.category)}
                        >
                            <option value="" disabled>
                                Choose a kind of event
                            </option>
                            {CATEGORIES.map(([value, label]) => (
                                <option key={value} value={value}>
                                    {label}
                                </option>
                            ))}
                        </select>
                    </div>
                </FormField>

                <FormField
                    id={id('tickets_url')}
                    label="Link to tickets (optional)"
                    hint="Where people buy a ticket or sign up."
                    errors={errors.tickets_url}
                >
                    <div className={inputShellClassName(Boolean(errors.tickets_url))}>
                        <input
                            id={id('tickets_url')}
                            name="tickets_url"
                            type="url"
                            className="registration-input"
                            defaultValue={values.tickets_url}
                            maxLength={LINK_MAX_LENGTH}
                            autoComplete="off"
                            aria-invalid={Boolean(errors.tickets_url)}
                            aria-describedby={describedBy(id('tickets_url'), errors.tickets_url, true)}
                        />
                    </div>
                </FormField>
            </FormGroup>

            <FormGroup id={id('where')} title="Where is it?">
                <div key={submissionCount} role="radiogroup" aria-labelledby={id('where')}>
                    {(
                        [
                            ['physical', 'At a place'],
                            ['web', 'Online'],
                        ] as const
                    ).map(([value, label]) => (
                        <label key={value} className="choice-line">
                            <input
                                type="radio"
                                name="location_type"
                                value={value}
                                defaultChecked={locationType === value}
                                onChange={() => setLocationType(value)}
                            />
                            {label}
                        </label>
                    ))}
                </div>

                {/* Hidden and not removed, so that a second thought loses nothing. */}
                <div hidden={isOnline}>
                    <AddressFields
                        idPrefix={idPrefix}
                        initialValues={values}
                        errors={errors}
                        streetLabel="Street and number (optional)"
                        townHint="Used to find the event in search. If yours is not listed, pick the nearest one."
                        previous={previousAddresses}
                        searchPlaces={searchPlaces}
                        searchAddresses={searchAddresses}
                        onTownChange={setTown}
                    />
                </div>
                <div hidden={!isOnline}>
                    <div className="grid gap-6">
                        <FormField
                            id={id('web_url')}
                            label="Link to join"
                            hint="Everyone who is logged in can see this."
                            errors={errors.web_url}
                        >
                            <div className={inputShellClassName(Boolean(errors.web_url))}>
                                <input
                                    id={id('web_url')}
                                    name="web_url"
                                    type="url"
                                    className="registration-input"
                                    defaultValue={values.web_url}
                                    maxLength={LINK_MAX_LENGTH}
                                    autoComplete="off"
                                    aria-invalid={Boolean(errors.web_url)}
                                    aria-describedby={describedBy(id('web_url'), errors.web_url, true)}
                                />
                            </div>
                        </FormField>
                        <FormField id={id('timezone')} label="Time zone" errors={errors.timezone}>
                            <div className={inputShellClassName(Boolean(errors.timezone))}>
                                <select
                                    // With `value` the form reset after an action would bring back the first option.
                                    key={`${submissionCount}-${browserZone}`}
                                    id={id('timezone')}
                                    name="timezone"
                                    className="registration-input cursor-pointer"
                                    defaultValue={timezone}
                                    onChange={(event) => setChosenZone(event.target.value)}
                                    aria-invalid={Boolean(errors.timezone)}
                                    aria-describedby={describedBy(id('timezone'), errors.timezone)}
                                >
                                    <option value="UTC">UTC</option>
                                    {zoneGroups.map(({ region, zones }) => (
                                        <optgroup key={region} label={region}>
                                            {zones.map(({ value, label }) => (
                                                <option key={value} value={value}>
                                                    {label}
                                                </option>
                                            ))}
                                        </optgroup>
                                    ))}
                                </select>
                            </div>
                        </FormField>
                    </div>
                </div>
            </FormGroup>

            <FormGroup id={id('when')} title="When is it?">
                <div className="grid items-start gap-6 sm:grid-cols-2">
                    {(
                        [
                            ['start_local', 'Starts'],
                            ['end_local', 'Ends'],
                        ] as const
                    ).map(([name, label]) => (
                        <FormField key={name} id={id(name)} label={label} hint={whoseClock} errors={errors[name]}>
                            <div className={inputShellClassName(Boolean(errors[name]))}>
                                <input
                                    id={id(name)}
                                    name={name}
                                    type="datetime-local"
                                    className="registration-input"
                                    defaultValue={values[name]}
                                    // Without it some browsers take a year of six digits.
                                    max="9999-12-31T23:59"
                                    aria-invalid={Boolean(errors[name])}
                                    aria-describedby={describedBy(id(name), errors[name], true)}
                                />
                            </div>
                        </FormField>
                    ))}
                </div>
            </FormGroup>

            {/* Beside the button, because the top of the form is out of sight from here. */}
            <FormMessage status={state.status} message={state.message} />
            <div>
                <SubmitButton pendingLabel={mode === 'create' ? 'Creating…' : 'Saving…'}>
                    {mode === 'create' ? 'Create event' : 'Save changes'}
                </SubmitButton>
            </div>
        </form>
    );
}

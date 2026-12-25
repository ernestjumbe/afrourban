'use client';

import { useActionState, useState, type ReactNode } from 'react';

import { FieldError, FormMessage, SubmitButton } from '@/components/account';

import {
    NAME_MAX_LENGTH,
    ORGANIZATION_TYPES,
    PHONE_MAX_LENGTH,
    WEBSITE_MAX_LENGTH,
    type OrganizationFormValues,
} from '../_lib/schemas';
import type { OrganizationFormState, PlaceSearchResult } from '../_lib/types';
import { PlacePicker } from './PlacePicker';

type OrganizationFormProps = {
    mode: 'create' | 'edit';
    /** `createOrganization`, or `updateOrganization` bound to the organization id. */
    action: (prev: OrganizationFormState, formData: FormData) => Promise<OrganizationFormState>;
    /** Server action behind the town field. */
    searchPlaces: (text: string) => Promise<PlaceSearchResult>;
    initialValues: OrganizationFormValues;
};

const initialState: OrganizationFormState = { status: 'idle' };

function shellClassName(hasError: boolean, extra = ''): string {
    return `registration-input-shell${hasError ? ' registration-input-shell--error' : ''}${extra ? ` ${extra}` : ''}`;
}

/** Ways to reach the organization. All optional. */
const CONTACT_FIELDS = [
    {
        name: 'website_url',
        label: 'Website (optional)',
        hint: 'Your own site, or a social media page.',
        type: 'url',
        autoComplete: 'url',
        maxLength: WEBSITE_MAX_LENGTH,
    },
    {
        name: 'contact_email',
        label: 'Contact email (optional)',
        hint: 'Everyone who is logged in can see this.',
        type: 'email',
        autoComplete: 'off',
        maxLength: 254,
    },
    {
        name: 'contact_phone',
        label: 'Phone (optional)',
        hint: 'Everyone who is logged in can see this.',
        type: 'tel',
        autoComplete: 'off',
        maxLength: PHONE_MAX_LENGTH,
    },
] as const;

type FieldProps = {
    id: string;
    label: string;
    hint?: string;
    errors?: string[];
    children: ReactNode;
};

function Field({ id, label, hint, errors, children }: FieldProps) {
    return (
        <div className="registration-field">
            <label htmlFor={id} className="registration-field__label">
                {label}
            </label>
            {children}
            {hint ? (
                <p id={`${id}-hint`} className="registration-field__hint">
                    {hint}
                </p>
            ) : null}
            <FieldError id={`${id}-error`} messages={errors} />
        </div>
    );
}

function describedBy(id: string, errors?: string[], hint = false): string | undefined {
    const ids = [hint ? `${id}-hint` : '', errors?.length ? `${id}-error` : ''].filter(Boolean);

    return ids.length > 0 ? ids.join(' ') : undefined;
}

/**
 * Shared create/edit organization form.
 *
 * `'use client'` boundary: `useActionState` for the Server Action result and
 * local state that hides the address while "online only" is ticked. The
 * action echoes the submitted `values`, which feed `defaultValue` so input
 * survives React's post-action form reset.
 */
export function OrganizationForm({ mode, action, searchPlaces, initialValues }: OrganizationFormProps) {
    const [state, formAction] = useActionState(action, initialState);
    const values = state.values ?? initialValues;
    const errors = state.fieldErrors ?? {};

    const [isOnlineOnly, setIsOnlineOnly] = useState(values.is_online_only === 'on');
    // React applies a <select>'s defaultValue only on mount, so React 19's post-action form reset
    // would restore the first value. Remount the select after each submission instead.
    const [submissionCount, setSubmissionCount] = useState(0);
    const [syncedState, setSyncedState] = useState(state);

    // Keep the toggle and type in step with the values the form is reset to.
    if (state !== syncedState) {
        setSyncedState(state);
        setIsOnlineOnly(values.is_online_only === 'on');
        setSubmissionCount((count) => count + 1);
    }

    const idPrefix = `organization-${mode}`;
    const ids = {
        name: `${idPrefix}-name`,
        description: `${idPrefix}-description`,
        type: `${idPrefix}-type`,
        online: `${idPrefix}-online`,
        place: `${idPrefix}-place`,
        address: `${idPrefix}-address`,
    };

    return (
        <form action={formAction} className="grid gap-6" noValidate>
            <FormMessage status={state.status} message={state.message} />

            <Field id={ids.name} label="Name" errors={errors.name}>
                <div className={shellClassName(Boolean(errors.name))}>
                    <input
                        id={ids.name}
                        name="name"
                        type="text"
                        className="registration-input"
                        defaultValue={values.name}
                        maxLength={NAME_MAX_LENGTH}
                        autoComplete="organization"
                        aria-invalid={Boolean(errors.name)}
                        aria-describedby={describedBy(ids.name, errors.name)}
                    />
                </div>
            </Field>

            <Field id={ids.description} label="Description" errors={errors.description}>
                <div className={shellClassName(Boolean(errors.description), 'items-stretch')}>
                    <textarea
                        id={ids.description}
                        name="description"
                        rows={5}
                        className="registration-input min-h-[7.5rem] resize-y"
                        defaultValue={values.description}
                        aria-invalid={Boolean(errors.description)}
                        aria-describedby={describedBy(ids.description, errors.description)}
                    />
                </div>
            </Field>

            <Field id={ids.type} label="Type" errors={errors.organization_type}>
                <div className={shellClassName(Boolean(errors.organization_type))}>
                    <select
                        id={ids.type}
                        name="organization_type"
                        className="registration-input cursor-pointer"
                        key={submissionCount}
                        defaultValue={values.organization_type}
                        aria-invalid={Boolean(errors.organization_type)}
                        aria-describedby={describedBy(ids.type, errors.organization_type)}
                    >
                        <option value="" disabled>
                            Choose a type
                        </option>
                        {ORGANIZATION_TYPES.map((type) => (
                            <option key={type.value} value={type.value}>
                                {type.label}
                            </option>
                        ))}
                    </select>
                </div>
            </Field>

            <div className="grid gap-2">
                <label htmlFor={ids.online} className="registration-terms">
                    <input
                        id={ids.online}
                        name="is_online_only"
                        type="checkbox"
                        className="registration-terms__checkbox"
                        defaultChecked={values.is_online_only === 'on'}
                        onChange={(event) => setIsOnlineOnly(event.target.checked)}
                        aria-describedby={describedBy(ids.online, errors.is_online_only)}
                    />
                    <span>Online only, no physical location</span>
                </label>
                <FieldError id={`${ids.online}-error`} messages={errors.is_online_only} />
            </div>

            {/* `hidden` does nothing on a grid, so the grid is inside. */}
            <div hidden={isOnlineOnly}>
                <div className="grid gap-6">
                    <Field
                        id={ids.place}
                        label="Town or city"
                        hint="Used to find you in search. If yours is not listed, pick the nearest one."
                        errors={errors.place_id}
                    >
                        <PlacePicker
                            id={ids.place}
                            initialId={values.place_id}
                            initialLabel={values.place_label}
                            hasError={Boolean(errors.place_id)}
                            describedBy={describedBy(ids.place, errors.place_id, true)}
                            search={searchPlaces}
                        />
                    </Field>
                    <Field
                        id={ids.address}
                        label="Address"
                        hint="Where members can find you."
                        errors={errors.physical_address}
                    >
                        <div className={shellClassName(Boolean(errors.physical_address), 'items-stretch')}>
                            <textarea
                                id={ids.address}
                                name="physical_address"
                                rows={3}
                                className="registration-input min-h-[4.5rem] resize-y"
                                defaultValue={values.physical_address}
                                autoComplete="street-address"
                                aria-invalid={Boolean(errors.physical_address)}
                                aria-describedby={describedBy(ids.address, errors.physical_address, true)}
                            />
                        </div>
                    </Field>
                </div>
            </div>

            {CONTACT_FIELDS.map(({ name, label, hint, ...input }) => {
                const id = `${idPrefix}-${name}`;

                return (
                    <Field key={name} id={id} label={label} hint={hint} errors={errors[name]}>
                        <div className={shellClassName(Boolean(errors[name]))}>
                            <input
                                {...input}
                                id={id}
                                name={name}
                                className="registration-input"
                                defaultValue={values[name]}
                                aria-invalid={Boolean(errors[name])}
                                aria-describedby={describedBy(id, errors[name], true)}
                            />
                        </div>
                    </Field>
                );
            })}

            <div>
                <SubmitButton pendingLabel={mode === 'create' ? 'Creating…' : 'Saving…'}>
                    {mode === 'create' ? 'Create organization' : 'Save changes'}
                </SubmitButton>
            </div>
        </form>
    );
}

'use client';

import { useActionState, useState } from 'react';

import { describedBy, FieldError, FormField, FormMessage, inputShellClassName, SubmitButton } from '@/components/account';
import { useFormResult } from '@/components/account/use-form-result';
import { AddressFields } from '@/components/address/AddressFields';
import type { AddressSearchResult, PlaceSearchResult } from '@/components/address/schemas';

import {
    NAME_MAX_LENGTH,
    ORGANIZATION_TYPES,
    PHONE_MAX_LENGTH,
    WEBSITE_MAX_LENGTH,
    type OrganizationFormValues,
} from '../_lib/schemas';
import type { OrganizationFormState } from '../_lib/types';

type OrganizationFormProps = {
    mode: 'create' | 'edit';
    /** `createOrganization`, or `updateOrganization` bound to the organization id. */
    action: (prev: OrganizationFormState, formData: FormData) => Promise<OrganizationFormState>;
    /** Server action behind the town field. */
    searchPlaces: (text: string) => Promise<PlaceSearchResult>;
    /** Server action behind "Find the address". */
    searchAddresses: (text: string) => Promise<AddressSearchResult>;
    initialValues: OrganizationFormValues;
};

const initialState: OrganizationFormState = { status: 'idle' };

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

/**
 * Shared create/edit organization form.
 *
 * `'use client'` boundary: `useActionState` for the Server Action result and
 * local state that hides the address while "online only" is ticked. The
 * action echoes the submitted `values`, which feed `defaultValue` so input
 * survives React's post-action form reset.
 */
export function OrganizationForm({ mode, action, searchPlaces, searchAddresses, initialValues }: OrganizationFormProps) {
    const [state, formAction] = useActionState(action, initialState);
    const form = useFormResult(state);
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

    const idPrefix = `brand-space-${mode}`;
    const ids = {
        name: `${idPrefix}-name`,
        description: `${idPrefix}-description`,
        type: `${idPrefix}-type`,
        online: `${idPrefix}-online`,
    };

    return (
        <form ref={form} action={formAction} className="grid gap-6" noValidate>
            <FormField id={ids.name} label="Name" errors={errors.name}>
                <div className={inputShellClassName(Boolean(errors.name))}>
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
            </FormField>

            <FormField id={ids.description} label="Description" errors={errors.description}>
                <div className={inputShellClassName(Boolean(errors.description), 'items-stretch')}>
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
            </FormField>

            <FormField id={ids.type} label="Type" errors={errors.organization_type}>
                <div className={inputShellClassName(Boolean(errors.organization_type))}>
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
            </FormField>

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
                <AddressFields
                    idPrefix={idPrefix}
                    initialValues={values}
                    errors={errors}
                    streetLabel="Street and number"
                    streetHint="Where members can find you."
                    townHint="Used to find you in search. If yours is not listed, pick the nearest one."
                    searchPlaces={searchPlaces}
                    searchAddresses={searchAddresses}
                />
            </div>

            {CONTACT_FIELDS.map(({ name, label, hint, ...input }) => {
                const id = `${idPrefix}-${name}`;

                return (
                    <FormField key={name} id={id} label={label} hint={hint} errors={errors[name]}>
                        <div className={inputShellClassName(Boolean(errors[name]))}>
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
                    </FormField>
                );
            })}

            {/* Beside the button, because the top of the form is out of sight from here. */}
            <FormMessage status={state.status} message={state.message} />
            <div>
                <SubmitButton pendingLabel={mode === 'create' ? 'Adding…' : 'Saving…'}>
                    {mode === 'create' ? 'Add Brand Space' : 'Save changes'}
                </SubmitButton>
            </div>
        </form>
    );
}

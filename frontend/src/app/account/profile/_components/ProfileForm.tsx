'use client';

import { useActionState, useState, type ReactNode } from 'react';

import { FieldError, FormMessage, SubmitButton } from '@/components/account';
import { initialFormState } from '@/lib/forms/form-state';

import { updateProfile } from '../actions';
import { BIO_MAX, DISPLAY_NAME_MAX, PHONE_NUMBER_MAX, type ProfileField } from '../_lib/schemas';

export type ProfileFormValues = Record<ProfileField, string>;

type ProfileFormProps = {
    initialValues: ProfileFormValues;
    /** Latest selectable date of birth (`YYYY-MM-DD`), computed on the server to avoid hydration drift. */
    maxDateOfBirth: string;
};

/**
 * Editable person-profile fields (FR-8).
 *
 * `'use client'` boundary: owns controlled inputs (so values survive React's
 * post-action form reset when the save fails), the live bio counter, and
 * `useActionState`. Submission goes to the `updateProfile` Server Action.
 */
export function ProfileForm({ initialValues, maxDateOfBirth }: ProfileFormProps) {
    const [state, formAction] = useActionState(updateProfile, initialFormState);
    const [values, setValues] = useState<ProfileFormValues>(initialValues);
    const fieldErrors = state.fieldErrors ?? {};

    function setValue(field: ProfileField, value: string) {
        setValues((current) => ({ ...current, [field]: value }));
    }

    return (
        <form action={formAction} className="registration-form__fields" noValidate>
            <FormMessage status={state.status} message={state.message} />

            <Field id="display_name" label="Display name" hint="Shown on your profile." errors={fieldErrors.display_name}>
                {(describedBy) => (
                    <input
                        id="display_name"
                        name="display_name"
                        type="text"
                        className="registration-input"
                        maxLength={DISPLAY_NAME_MAX}
                        autoComplete="nickname"
                        value={values.display_name}
                        onChange={(event) => setValue('display_name', event.target.value)}
                        aria-describedby={describedBy}
                        aria-invalid={Boolean(fieldErrors.display_name)}
                    />
                )}
            </Field>

            <Field
                id="bio"
                label="Bio"
                hint={`${values.bio.length}/${BIO_MAX}`}
                errors={fieldErrors.bio}
                multiline
            >
                {(describedBy) => (
                    <textarea
                        id="bio"
                        name="bio"
                        rows={5}
                        className="registration-input min-h-[7.5rem] resize-y py-3 leading-6"
                        maxLength={BIO_MAX}
                        value={values.bio}
                        onChange={(event) => setValue('bio', event.target.value)}
                        aria-describedby={describedBy}
                        aria-invalid={Boolean(fieldErrors.bio)}
                    />
                )}
            </Field>

            <Field id="phone_number" label="Phone number" errors={fieldErrors.phone_number}>
                {(describedBy) => (
                    <input
                        id="phone_number"
                        name="phone_number"
                        type="tel"
                        className="registration-input"
                        maxLength={PHONE_NUMBER_MAX}
                        autoComplete="tel"
                        value={values.phone_number}
                        onChange={(event) => setValue('phone_number', event.target.value)}
                        aria-describedby={describedBy}
                        aria-invalid={Boolean(fieldErrors.phone_number)}
                    />
                )}
            </Field>

            <Field
                id="date_of_birth"
                label="Date of birth"
                hint="Used to show your age as self-declared. Leave empty to remove it."
                errors={fieldErrors.date_of_birth}
            >
                {(describedBy) => (
                    <input
                        id="date_of_birth"
                        name="date_of_birth"
                        type="date"
                        className="registration-input [color-scheme:dark]"
                        max={maxDateOfBirth}
                        autoComplete="bday"
                        value={values.date_of_birth}
                        onChange={(event) => setValue('date_of_birth', event.target.value)}
                        aria-describedby={describedBy}
                        aria-invalid={Boolean(fieldErrors.date_of_birth)}
                    />
                )}
            </Field>

            <div>
                <SubmitButton>Save profile</SubmitButton>
            </div>
        </form>
    );
}

type FieldProps = {
    id: ProfileField;
    label: string;
    hint?: string;
    errors?: string[];
    multiline?: boolean;
    children: (describedBy: string | undefined) => ReactNode;
};

function Field({ id, label, hint, errors, multiline, children }: FieldProps) {
    const hintId = `${id}-hint`;
    const errorId = `${id}-error`;
    const hasErrors = Boolean(errors && errors.length > 0);
    const describedBy = [hint ? hintId : null, hasErrors ? errorId : null].filter(Boolean).join(' ') || undefined;
    const shellClassName = [
        'registration-input-shell',
        multiline ? 'items-stretch' : null,
        hasErrors ? 'registration-input-shell--error' : null,
    ]
        .filter(Boolean)
        .join(' ');

    return (
        <div className="registration-field">
            <label htmlFor={id} className="registration-field__label">
                {label}
            </label>
            <div className={shellClassName}>{children(describedBy)}</div>
            {hint ? (
                <p id={hintId} className="registration-field__hint">
                    {hint}
                </p>
            ) : null}
            <FieldError id={errorId} messages={errors} />
        </div>
    );
}

'use client';

import { useActionState, useState, type ReactNode } from 'react';

import { FieldError, FormMessage, SubmitButton } from '@/components/account';
import { formatDateOfBirth } from '@/lib/date-of-birth';
import { initialFormState } from '@/lib/forms/form-state';

import { updateProfile } from '../actions';
import { BIO_MAX, DISPLAY_NAME_MAX, PHONE_NUMBER_MAX, type ProfileField } from '../_lib/schemas';

export type ProfileFormValues = Record<ProfileField, string>;

type ProfileFormProps = {
    initialValues: ProfileFormValues;
    /** The date already set, which only staff can change, or `null` to ask for it (FR-56, FR-58). */
    dateOfBirth: string | null;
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
export function ProfileForm({ initialValues, dateOfBirth, maxDateOfBirth }: ProfileFormProps) {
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
                        className="registration-input min-h-[7.5rem] resize-y"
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

            {dateOfBirth ? (
                <dl className="registration-field m-0">
                    <dt className="registration-field__label">Date of birth</dt>
                    <dd className="fact-value m-0">{formatDateOfBirth(dateOfBirth)}</dd>
                    <dd className="registration-field__hint m-0">
                        We never show your date of birth to others. Contact us if this is wrong.
                    </dd>
                </dl>
            ) : (
                <Field
                    id="date_of_birth"
                    label="Date of birth"
                    hint="You can set this once. Until then your profile is private."
                    errors={fieldErrors.date_of_birth}
                >
                    {(describedBy) => (
                        <input
                            id="date_of_birth"
                            name="date_of_birth"
                            type="date"
                            className="registration-input"
                            max={maxDateOfBirth}
                            autoComplete="bday"
                            value={values.date_of_birth}
                            onChange={(event) => setValue('date_of_birth', event.target.value)}
                            aria-describedby={describedBy}
                            aria-invalid={Boolean(fieldErrors.date_of_birth)}
                        />
                    )}
                </Field>
            )}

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

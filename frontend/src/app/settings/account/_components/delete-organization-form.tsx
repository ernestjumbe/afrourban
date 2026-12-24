'use client';

import { useActionState, useEffect, useId, useRef, useState } from 'react';

import { displayFontClass } from '@/lib/display-font';

import { deleteOrganizationAction } from '../actions';
import { organizationNameMatches } from '../_lib/schemas';
import { IDLE_STATE } from '../_lib/types';

type DeleteOrganizationFormProps = {
    organization: { id: number; name: string; event_count: number; upcoming_event_count: number };
};

function plural(count: number, word: string): string {
    return `${count} ${word}${count === 1 ? '' : 's'}`;
}

/**
 * One organization row with an inline, typed-name confirmation.
 *
 * `'use client'` boundary: holds the open/closed state and the typed name.
 * The delete button unlocks only when the name matches (ignoring case).
 */
export function DeleteOrganizationForm({ organization }: DeleteOrganizationFormProps) {
    const [isOpen, setIsOpen] = useState(false);
    const [typedName, setTypedName] = useState('');
    const [state, formAction, isPending] = useActionState(deleteOrganizationAction, IDLE_STATE);
    const inputId = useId();
    const inputRef = useRef<HTMLInputElement>(null);
    const openButtonRef = useRef<HTMLButtonElement>(null);
    const wasOpen = useRef(false);

    // Move focus into the panel when it opens, and back to its trigger when it closes.
    useEffect(() => {
        if (isOpen) {
            inputRef.current?.focus();
        } else if (wasOpen.current) {
            openButtonRef.current?.focus();
        }

        wasOpen.current = isOpen;
    }, [isOpen]);
    const fieldErrors = state.status === 'error' ? state.fieldErrors : {};
    const formError = state.status === 'error' ? state.formError : null;
    const nameError = fieldErrors.confirmName?.[0];
    const canSubmit = organizationNameMatches(typedName, organization.name) && !isPending;

    return (
        <div className="account-organization__inner">
            <div className="account-organization__summary">
                <div>
                    <p className={`account-organization__name ${displayFontClass(organization.name)}`}>{organization.name}</p>
                    <p className="account-organization__meta">
                        {plural(organization.event_count, 'event')}, {organization.upcoming_event_count} upcoming
                    </p>
                </div>
                {!isOpen && (
                    <button
                        ref={openButtonRef}
                        type="button"
                        className="btn btn-danger"
                        aria-label={`Delete organization ${organization.name}`}
                        onClick={() => setIsOpen(true)}
                    >
                        Delete organization
                    </button>
                )}
            </div>

            {isOpen && (
                <form action={formAction} className="account-organization__confirm" noValidate>
                    <input type="hidden" name="organizationId" value={organization.id} />

                    <p className="account-warning">
                        This deletes {organization.name} and {plural(organization.event_count, 'event')} immediately. There is no grace
                        period and it cannot be undone.
                    </p>

                    <label className="registration-field" htmlFor={inputId}>
                        <span className="registration-field__label">Type the organization name</span>
                        <div className={nameError ? 'registration-input-shell registration-input-shell--error' : 'registration-input-shell'}>
                            <input
                                ref={inputRef}
                                id={inputId}
                                name="confirmName"
                                className="registration-input"
                                placeholder={organization.name}
                                autoComplete="off"
                                value={typedName}
                                aria-invalid={Boolean(nameError)}
                                aria-describedby={nameError ? `${inputId}-error` : undefined}
                                disabled={isPending}
                                onChange={(event) => setTypedName(event.target.value)}
                            />
                        </div>
                        {nameError && (
                            <p id={`${inputId}-error`} className="registration-field__error" role="alert">
                                {nameError}
                            </p>
                        )}
                    </label>

                    {formError && (
                        <div className="registration-error-box" role="alert">
                            <p>{formError}</p>
                        </div>
                    )}

                    <div className="account-actions account-actions--stacked">
                        <button
                            type="submit"
                            className="btn btn-danger"
                            aria-label={`Delete ${organization.name} permanently`}
                            disabled={!canSubmit}
                        >
                            {isPending ? 'Deleting…' : 'Delete permanently'}
                        </button>
                        <button
                            type="button"
                            className="account-text-button"
                            disabled={isPending}
                            onClick={() => {
                                setIsOpen(false);
                                setTypedName('');
                            }}
                        >
                            Keep it
                        </button>
                    </div>
                </form>
            )}
        </div>
    );
}

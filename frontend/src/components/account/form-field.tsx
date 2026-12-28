import type { ReactNode } from 'react';

import { FieldError } from './field-error';

export type FormFieldProps = {
    id: string;
    label: string;
    hint?: string;
    errors?: string[];
    children: ReactNode;
};

/** A label, its field, a hint and the errors. Give the field `describedBy(...)`, so that the last two are read out. */
export function FormField({ id, label, hint, errors, children }: FormFieldProps) {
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

export function describedBy(id: string, errors?: string[], hint = false): string | undefined {
    const ids = [hint ? `${id}-hint` : '', errors?.length ? `${id}-error` : ''].filter(Boolean);

    return ids.length > 0 ? ids.join(' ') : undefined;
}

export function inputShellClassName(hasError: boolean, extra = ''): string {
    return `registration-input-shell${hasError ? ' registration-input-shell--error' : ''}${extra ? ` ${extra}` : ''}`;
}

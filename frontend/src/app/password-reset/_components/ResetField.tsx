import { FieldError } from '@/components/account';

type ResetFieldProps = {
    id: string;
    name: string;
    label: string;
    type: 'email' | 'password';
    autoComplete: string;
    errors?: string[];
    hint?: string;
    defaultValue?: string;
};

/** Labelled input in the sign-up and login form style, shared by both password reset forms. */
export function ResetField({ id, name, label, type, autoComplete, errors, hint, defaultValue }: ResetFieldProps) {
    const hasError = Boolean(errors?.length);
    const errorId = `${id}-error`;
    const hintId = `${id}-hint`;
    const describedBy = [hint && hintId, hasError && errorId].filter(Boolean).join(' ') || undefined;

    return (
        <div className="registration-field">
            <label htmlFor={id} className="registration-field__label">
                {label}
            </label>
            <div className={hasError ? 'registration-input-shell registration-input-shell--error' : 'registration-input-shell'}>
                <input
                    id={id}
                    name={name}
                    type={type}
                    className="registration-input"
                    autoComplete={autoComplete}
                    defaultValue={defaultValue}
                    aria-invalid={hasError || undefined}
                    aria-describedby={describedBy}
                />
            </div>
            {hint && (
                <p id={hintId} className="registration-field__hint">
                    {hint}
                </p>
            )}
            <FieldError id={errorId} messages={errors} />
        </div>
    );
}

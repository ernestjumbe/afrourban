import { FieldError } from '@/components/account';

type SettingsFieldProps = {
    id: string;
    name: string;
    label: string;
    type: 'text' | 'password';
    autoComplete: string;
    errors?: string[];
    hint?: string;
    defaultValue?: string;
};

/** Labelled input in the auth-form style (`registration-field` / `registration-input` in globals.css). */
export function SettingsField({ id, name, label, type, autoComplete, errors, hint, defaultValue }: SettingsFieldProps) {
    const errorId = `${id}-error`;
    const hintId = `${id}-hint`;
    const describedBy = [hint ? hintId : null, errors?.length ? errorId : null].filter(Boolean).join(' ') || undefined;

    return (
        <div className="registration-field">
            <label htmlFor={id} className="registration-field__label">
                {label}
            </label>
            <div
                className={
                    errors?.length ? 'registration-input-shell registration-input-shell--error' : 'registration-input-shell'
                }
            >
                <input
                    id={id}
                    name={name}
                    type={type}
                    className="registration-input"
                    autoComplete={autoComplete}
                    defaultValue={defaultValue}
                    aria-invalid={errors?.length ? true : undefined}
                    aria-describedby={describedBy}
                    spellCheck={false}
                    autoCapitalize="none"
                />
            </div>
            {hint ? (
                <p id={hintId} className="m-0 text-[12.5px] leading-5 text-white/45">
                    {hint}
                </p>
            ) : null}
            <FieldError id={errorId} messages={errors} />
        </div>
    );
}

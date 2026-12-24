export type FieldErrorProps = {
    /** Referenced by the input's `aria-describedby`. */
    id: string;
    messages?: string[];
};

/** Inline validation text rendered under a form control; nothing when there are no messages. */
export function FieldError({ id, messages }: FieldErrorProps) {
    if (!messages || messages.length === 0) {
        return null;
    }

    return (
        <div id={id} className="space-y-1">
            {messages.map((message) => (
                <p key={message} className="registration-field__error">
                    {message}
                </p>
            ))}
        </div>
    );
}

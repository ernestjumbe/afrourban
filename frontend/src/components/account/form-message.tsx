export type FormMessageStatus = 'idle' | 'success' | 'error';

export type FormMessageProps = {
    status: FormMessageStatus;
    message?: string;
};

/**
 * Top-of-form summary banner. Success is announced politely (`role="status"`),
 * errors assertively (`role="alert"`). Renders nothing when idle or empty.
 */
export function FormMessage({ status, message }: FormMessageProps) {
    if (status === 'idle' || !message) {
        return null;
    }

    if (status === 'success') {
        return (
            <div
                role="status"
                className="message"
            >
                <p>{message}</p>
            </div>
        );
    }

    return (
        <div
            role="alert"
            className="message message--error"
        >
            <p>{message}</p>
        </div>
    );
}

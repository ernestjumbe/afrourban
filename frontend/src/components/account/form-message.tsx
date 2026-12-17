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
                className="rounded-xl border border-[var(--color-gold)]/25 border-l-2 border-l-[var(--color-gold)] bg-[var(--color-gold)]/[0.06] px-4 py-3 text-[13.5px] leading-6 text-white/80"
            >
                <p className="m-0">{message}</p>
            </div>
        );
    }

    return (
        <div
            role="alert"
            className="rounded-xl border border-[#f87171]/20 border-l-2 border-l-[#f87171] bg-[#f87171]/[0.05] px-4 py-3 text-[13.5px] leading-6 text-[#f87171]"
        >
            <p className="m-0">{message}</p>
        </div>
    );
}

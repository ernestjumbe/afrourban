export type CancelDeletionState =
    | { status: 'idle' }
    | { status: 'cancelled' }
    /** `canRetry` is false when the link itself was refused: pressing again cannot succeed. */
    | { status: 'error'; message: string; canRetry: boolean };

export const INVALID_LINK_MESSAGE =
    'This link is invalid or has expired. If you already kept your account, log in as usual.';

export const UNAVAILABLE_MESSAGE = 'We could not reach AfroUrban right now. Please try again.';

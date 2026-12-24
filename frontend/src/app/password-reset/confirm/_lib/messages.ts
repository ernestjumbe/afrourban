export type ConfirmResetState =
    | { status: 'idle' }
    | { status: 'changed' }
    /** The link itself was refused: trying again cannot work. */
    | { status: 'invalid-link' }
    | { status: 'error'; message?: string; fieldErrors?: Record<string, string[]> };

export const INVALID_LINK_MESSAGE = 'This link no longer works. It may have expired, or it was already used.';

export const UNAVAILABLE_MESSAGE = 'We could not reach AfroUrban right now. Please try again.';

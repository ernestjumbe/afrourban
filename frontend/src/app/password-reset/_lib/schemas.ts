import { z } from 'zod';

export const RequestResetInputSchema = z.object({
    email: z.string().trim().min(1, 'Enter your email address.').email('Enter a valid email address.'),
});

export type RequestResetState =
    | { status: 'idle' }
    /** Shown for every address, so the page never reveals whether an account exists. */
    | { status: 'sent' }
    | { status: 'error'; email: string; message?: string; emailErrors?: string[] };

export const UNAVAILABLE_MESSAGE = 'We could not reach AfroUrban right now. Please try again.';

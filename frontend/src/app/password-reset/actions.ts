'use server';

import { requestPasswordReset } from '@/lib/auth/django';

import { type RequestResetState, RequestResetInputSchema, UNAVAILABLE_MESSAGE } from './_lib/schemas';

/** Ask for a password reset email. Public: no session needed. */
export async function requestPasswordResetAction(_prevState: RequestResetState, formData: FormData): Promise<RequestResetState> {
    const value = formData.get('email');
    const email = typeof value === 'string' ? value : '';
    const parsed = RequestResetInputSchema.safeParse({ email });

    if (!parsed.success) {
        return { status: 'error', email, emailErrors: [parsed.error.issues[0]?.message ?? 'Enter a valid email address.'] };
    }

    const result = await requestPasswordReset(parsed.data.email);

    if (result.ok) {
        return { status: 'sent' };
    }

    // Django refuses only a badly formed address: it never says whether an account exists.
    return result.code === 'rejected'
        ? { status: 'error', email, emailErrors: ['Enter a valid email address.'] }
        : { status: 'error', email, message: UNAVAILABLE_MESSAGE };
}

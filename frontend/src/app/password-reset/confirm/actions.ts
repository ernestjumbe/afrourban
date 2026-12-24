'use server';

import { confirmPasswordReset } from '@/lib/auth/django';
import { formDataToStrings, zodFieldErrors } from '@/lib/forms/form-state';

import { type ConfirmResetState, UNAVAILABLE_MESSAGE } from './_lib/messages';
import { NewPasswordSchema, PasswordErrorsSchema, ResetTokenSchema } from './_lib/schemas';

/** Set a new password with the emailed token. Public: no session needed. Never log the token. */
export async function confirmPasswordResetAction(_prevState: ConfirmResetState, formData: FormData): Promise<ConfirmResetState> {
    const values = formDataToStrings(formData, ['token', 'password', 'password_confirm']);
    const token = ResetTokenSchema.safeParse(values.token);

    if (!token.success) {
        return { status: 'invalid-link' };
    }

    const passwords = NewPasswordSchema.safeParse(values);

    if (!passwords.success) {
        return { status: 'error', fieldErrors: zodFieldErrors(passwords.error) };
    }

    const result = await confirmPasswordReset({
        token: token.data,
        password: passwords.data.password,
        passwordConfirm: passwords.data.password_confirm,
    });

    if (result.ok) {
        return { status: 'changed' };
    }

    if (result.code !== 'rejected') {
        return { status: 'error', message: UNAVAILABLE_MESSAGE };
    }

    const passwordErrors = PasswordErrorsSchema.safeParse(result.problem.errors);

    // Anything that is not about the password is about the link.
    return passwordErrors.success && Object.keys(passwordErrors.data).length > 0
        ? { status: 'error', fieldErrors: passwordErrors.data }
        : { status: 'invalid-link' };
}

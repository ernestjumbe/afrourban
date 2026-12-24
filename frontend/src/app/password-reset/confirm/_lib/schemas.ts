import { z } from 'zod';

/** Mirrors Django's `PasswordResetConfirmSerializer`. Django also refuses common and all-number passwords. */
export const PASSWORD_MIN_LENGTH = 8;

/** `<uid>:<token>` from the emailed link. */
export const ResetTokenSchema = z.string().trim().min(1).max(200);

export const NewPasswordSchema = z
    .object({
        // Passwords are never trimmed.
        password: z
            .string()
            .min(1, 'Enter a new password.')
            .min(PASSWORD_MIN_LENGTH, `Your password must be at least ${PASSWORD_MIN_LENGTH} characters.`),
        password_confirm: z.string().min(1, 'Confirm your new password.'),
    })
    .superRefine((value, ctx) => {
        if (value.password_confirm && value.password !== value.password_confirm) {
            ctx.addIssue({ code: z.ZodIssueCode.custom, path: ['password_confirm'], message: 'Passwords do not match.' });
        }
    });

/** The part of Django's `errors` that belongs under the password fields; other keys are dropped. */
export const PasswordErrorsSchema = z.object({
    password: z.array(z.string()).optional(),
    password_confirm: z.array(z.string()).optional(),
});

import { z } from 'zod';

import type { FormState } from '@/lib/forms/form-state';

/**
 * Mirrors `User.USERNAME_INPUT_PATTERN` / `validate_username_format` in
 * `backend/apps/users/{models,services}.py`: 3–30 characters, at least one
 * letter, no leading '.', only letters, numbers, '_' and '.'. The backend
 * strips whitespace first, so we do too. Uniqueness and the change cooldown are
 * left to the server.
 */
export const USERNAME_MIN_LENGTH = 3;
export const USERNAME_MAX_LENGTH = 30;

export const UsernameInputSchema = z.object({
    username: z
        .string()
        .trim()
        .min(1, 'Enter a username.')
        .min(USERNAME_MIN_LENGTH, `Username must be at least ${USERNAME_MIN_LENGTH} characters.`)
        .max(USERNAME_MAX_LENGTH, `Username must be at most ${USERNAME_MAX_LENGTH} characters.`)
        .regex(/^[A-Za-z0-9_.]+$/, "Use only letters, numbers, '_' or '.'.")
        .regex(/[A-Za-z]/, 'Username must contain at least one letter.')
        .refine((value) => !value.startsWith('.'), "Username cannot start with '.'."),
});

export type UsernameInput = z.infer<typeof UsernameInputSchema>;

/**
 * Mirrors `PasswordChangeSerializer`: `new_password` has `min_length=8` and
 * must equal `new_password_confirm`. Django's password validators (common,
 * numeric, similarity) run on the server. The backend does not require the
 * new password to differ from the current one, so neither do we. Passwords
 * are never trimmed.
 */
export const PASSWORD_MIN_LENGTH = 8;

export const PasswordChangeInputSchema = z
    .object({
        old_password: z.string().min(1, 'Enter your current password.'),
        new_password: z
            .string()
            .min(1, 'Enter a new password.')
            .min(PASSWORD_MIN_LENGTH, `New password must be at least ${PASSWORD_MIN_LENGTH} characters.`),
        new_password_confirm: z.string().min(1, 'Confirm your new password.'),
    })
    .superRefine((value, ctx) => {
        if (value.new_password_confirm && value.new_password !== value.new_password_confirm) {
            ctx.addIssue({
                code: z.ZodIssueCode.custom,
                path: ['new_password_confirm'],
                message: 'Passwords do not match.',
            });
        }
    });

export type PasswordChangeInput = z.infer<typeof PasswordChangeInputSchema>;

/** `UsernameChangeOutputSerializer` (`PATCH /auth/username/` → 200). */
export const UsernameChangeResponseSchema = z.object({
    id: z.number(),
    username: z.string(),
    cooldown_days: z.number(),
    next_allowed_at: z.string(),
});

export type UsernameChangeResponse = z.infer<typeof UsernameChangeResponseSchema>;

/** Username form state also carries the submitted username so a failed attempt keeps it in the field. */
export type UsernameFormState = FormState & { values?: { username: string } };

export const USERNAME_FIELDS = ['username'] as const;
export const PASSWORD_FIELDS = ['old_password', 'new_password', 'new_password_confirm'] as const;

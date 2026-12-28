import { z } from 'zod';

import { RequiredDateOfBirthSchema } from '@/lib/date-of-birth';

// ---------------------------------------------------------------------------
// Registration form input schemas
// ---------------------------------------------------------------------------

/** Username format: 3-30 chars, at least one letter, not start with '.', only [A-Za-z0-9_.] */
const USERNAME_REGEX = /^(?!\.)(?=.*[A-Za-z])[A-Za-z0-9_.]+$/;

export const registrationUsernameSchema = z
    .string()
    .trim()
    .min(3, 'Username must be at least 3 characters')
    .max(30, 'Username must be at most 30 characters')
    .regex(
        USERNAME_REGEX,
        'Username must contain at least one letter and use only letters, numbers, underscores, or dots',
    );

export const registrationEmailSchema = z
    .string()
    .trim()
    .email('Please enter a valid email address')
    .max(255, 'Email must be at most 255 characters')
    .transform((v) => v.toLowerCase());

export const registrationPasswordSchema = z
    .string()
    .min(8, 'Password must be at least 8 characters');

// ---------------------------------------------------------------------------
// Composite registration input schema
// ---------------------------------------------------------------------------

export const RegistrationInputSchema = z
    .object({
        username: registrationUsernameSchema,
        email: registrationEmailSchema,
        dateOfBirth: RequiredDateOfBirthSchema,
        password: z.string(),
        passwordConfirm: z.string(),
        authMethod: z.enum(['passkey', 'password']),
        acceptedTerms: z.literal(true, {
            errorMap: () => ({
                message:
                    'You must accept the Terms of Service',
            }),
        }),
    })
    .refine((data) => data.password === data.passwordConfirm, {
        message: 'Passwords do not match',
        path: ['passwordConfirm'],
    })
    .refine(
        (data) => {
            // Password strength only enforced in password mode.
            // In passkey mode the password is server-generated and bypasses this.
            if (data.authMethod === 'password') {
                return data.password.length >= 8;
            }
            return true;
        },
        {
            message: 'Password must be at least 8 characters',
            path: ['password'],
        },
    );

export type RegistrationInput = z.infer<typeof RegistrationInputSchema>;

// ---------------------------------------------------------------------------
// API request shape sent to the server (passwordConfirm excluded after
// client-side match validation)
// ---------------------------------------------------------------------------
export type RegistrationApiPayload = Omit<
    RegistrationInput,
    'passwordConfirm' | 'acceptedTerms' | 'dateOfBirth'
> & {
    password_confirm: string;
    date_of_birth: string;
};

// ---------------------------------------------------------------------------
// API response schemas — Django REST Framework output shapes
// ---------------------------------------------------------------------------

/** Success response from POST /api/v1/auth/register/ (201) */
export const RegisterSuccessSchema = z.object({
    id: z.number().int().positive(),
    email: z.string().email(),
    profile: z.object({
        display_name: z.string(),
        avatar: z.string().nullable(),
        avatar_small: z.string().nullish(),
    }),
    created_at: z.string().datetime(),
});

export type RegisterSuccess = z.infer<typeof RegisterSuccessSchema>;

/** Field-level error response from DRF (400) */
export const RegisterErrorSchema = z.record(z.string(), z.array(z.string()));

export type RegisterError = z.infer<typeof RegisterErrorSchema>;

// ---------------------------------------------------------------------------
// Email verification schemas
// ---------------------------------------------------------------------------

/** Input to POST /api/v1/auth/email-verification/verify/ */
export const VerifyEmailInputSchema = z.object({
    token: z.string().min(1, 'Verification token is required'),
});

export type VerifyEmailInput = z.infer<typeof VerifyEmailInputSchema>;

/** Success response (200) */
export const VerifyEmailSuccessSchema = z.object({
    status: z.literal('ok'),
});

/** Error response (400) — non-field detail error */
export const VerifyEmailErrorSchema = z.object({
    detail: z.string(),
});

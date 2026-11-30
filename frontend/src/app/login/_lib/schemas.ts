import { z } from 'zod';

export const LoginInputSchema = z.object({
    email: z
        .string()
        .trim()
        .min(1, 'Enter your email address')
        .email('Please enter a valid email address')
        .transform((value) => value.toLowerCase()),
    password: z.string().min(1, 'Enter your password'),
});

export type LoginInput = z.infer<typeof LoginInputSchema>;

export const PasskeyLoginInputSchema = z.object({
    challengeId: z.string().min(1),
    credential: z.string().min(1),
});

export function toFieldErrors(error: z.ZodError): Record<string, string[]> {
    const fieldErrors: Record<string, string[]> = {};

    for (const issue of error.issues) {
        const key = String(issue.path[0] ?? '_form');

        (fieldErrors[key] ??= []).push(issue.message);
    }

    return fieldErrors;
}

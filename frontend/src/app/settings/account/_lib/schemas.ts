import { z } from 'zod';

/** The exact word Django requires in `confirm`. Case and spacing matter. */
export const DELETE_CONFIRMATION = 'DELETE';

export const DeleteAccountInputSchema = z.object({
    password: z.string().min(1, 'Enter your password'),
    confirm: z.literal(DELETE_CONFIRMATION, {
        errorMap: () => ({ message: `Type ${DELETE_CONFIRMATION} to confirm` }),
    }),
});

export const DeleteOrganizationInputSchema = z.object({
    organizationId: z.coerce.number().int().positive(),
    confirmName: z.string().trim().min(1, 'Type the organization name to confirm'),
});

export type DeleteAccountInput = z.infer<typeof DeleteAccountInputSchema>;
export type DeleteOrganizationInput = z.infer<typeof DeleteOrganizationInputSchema>;

export function toFieldErrors(error: z.ZodError): Record<string, string[]> {
    return Object.fromEntries(
        Object.entries(error.flatten().fieldErrors).filter((entry): entry is [string, string[]] => Boolean(entry[1]?.length)),
    );
}

/** The client-side check that unlocks the organization delete button. */
export function organizationNameMatches(typed: string, name: string): boolean {
    const normalise = (value: string) => value.trim().replace(/\s+/g, ' ').toLocaleLowerCase();

    return typed.trim() !== '' && normalise(typed) === normalise(name);
}

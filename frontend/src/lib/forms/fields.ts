import { z } from 'zod';

// Form fields that several forms check in the same way (client + server safe).

/** A field that may stay empty: a blank one is sent as `null`. */
export const optionalText = z
    .string()
    .trim()
    .nullish()
    .transform((value) => value || null);

/** Text that may stay empty, up to a length. */
export const optionalTextUpTo = (max: number) =>
    optionalText.refine((value) => value === null || value.length <= max, `Use ${max} characters or fewer.`);

/** People type `example.com`, so add the `https://` for them. */
function webAddress(value: string): string {
    return /^[a-z]+:\/\//i.test(value) ? value : `https://${value}`;
}

function isWebAddress(value: string): boolean {
    try {
        const url = new URL(value);

        return ['http:', 'https:'].includes(url.protocol) && url.hostname.includes('.');
    } catch {
        return false;
    }
}

/** A link that may stay empty. */
export const optionalWebLink = (max: number) =>
    optionalText
        .transform((value) => (value ? webAddress(value) : null))
        .refine((value) => value === null || isWebAddress(value), 'Enter a web address, like example.com.')
        .refine((value) => value === null || value.length <= max, `Use ${max} characters or fewer.`);

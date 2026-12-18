const dateFormatter = new Intl.DateTimeFormat('en-GB', { dateStyle: 'long', timeZone: 'UTC' });

/** `2026-12-24T09:30:00Z` → `24 December 2026` (UTC, so server output is stable); `null` when unparseable. */
export function formatChangeDate(iso: string): string | null {
    const time = Date.parse(iso);

    return Number.isNaN(time) ? null : dateFormatter.format(new Date(time));
}

const ISO_DATETIME = /\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?/;

/**
 * The backend's cooldown error is `Username can be changed again at <ISO datetime>.`
 * Rewrite it with a readable date; fall back to the backend text unchanged.
 */
export function readableCooldownMessage(message: string): string {
    const match = ISO_DATETIME.exec(message);
    const date = match ? formatChangeDate(match[0]) : null;

    return date ? `You can change your username again on ${date}.` : message;
}

/** Keep only errors for `fields`; everything else (e.g. `non_field_errors`) is returned as extra messages. */
export function splitFieldErrors(
    fieldErrors: Record<string, string[]>,
    fields: readonly string[],
): { fieldErrors: Record<string, string[]>; other: string[] } {
    const known: Record<string, string[]> = {};
    const other: string[] = [];

    for (const [key, messages] of Object.entries(fieldErrors)) {
        if (fields.includes(key)) {
            known[key] = messages;
        } else {
            other.push(...messages);
        }
    }

    return { fieldErrors: known, other };
}

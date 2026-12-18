/** Format an ISO date (YYYY-MM-DD) as e.g. "1 Dec 2026", independent of the server time zone. */
export function formatLegalDate(isoDate: string): string {
    const [year, month, day] = isoDate.split('-').map(Number);

    return new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(
        new Date(Date.UTC(year, month - 1, day)),
    );
}

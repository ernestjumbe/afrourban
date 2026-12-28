/** Every time zone name, `UTC` first. Make it on the server: a browser can know other names, and then the two would differ. */
export function timeZones(): string[] {
    return ['UTC', ...Intl.supportedValuesOf('timeZone').filter((name) => name.includes('/') && !name.startsWith('Etc/'))];
}

export type TimeZoneGroup = { region: string; zones: { value: string; label: string }[] };

/** `America/Argentina/Salta` as "Argentina, Salta" under "America". */
export function groupTimeZones(names: string[]): TimeZoneGroup[] {
    const groups = new Map<string, TimeZoneGroup>();

    for (const value of names) {
        const [region = '', ...rest] = value.replaceAll('_', ' ').split('/');

        if (rest.length > 0) {
            const group = groups.get(region) ?? { region, zones: [] };

            group.zones.push({ value, label: rest.join(', ') });
            groups.set(region, group);
        }
    }

    return [...groups.values()];
}

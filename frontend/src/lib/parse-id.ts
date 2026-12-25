/** Parse a route/action id; only positive safe integers are accepted. */
export function parseId(value: unknown): number | null {
    const text = typeof value === 'number' ? String(value) : value;

    if (typeof text !== 'string' || !/^\d+$/.test(text)) {
        return null;
    }

    const id = Number(text);

    return Number.isSafeInteger(id) && id > 0 ? id : null;
}

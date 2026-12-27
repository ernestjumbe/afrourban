/** Read a `?page=` value; anything but a positive whole number means page 1. */
export function parsePage(value: string | string[] | undefined): number {
    const text = Array.isArray(value) ? value[0] : value;

    if (!text || !/^\d+$/.test(text)) {
        return 1;
    }

    const page = Number(text);

    return Number.isSafeInteger(page) && page > 0 ? page : 1;
}

/**
 * Link to a page of a list, keeping filters such as `search`. `param` is for pages with
 * several lists: it is also the `id` of the list's section, so the link opens at that list.
 */
export function pageHref(path: string, page: number, filters: Record<string, string> = {}, param = 'page'): string {
    const query = new URLSearchParams(Object.entries(filters).filter(([, value]) => value));

    if (page > 1) {
        query.set(param, String(page));
    } else {
        query.delete(param);
    }

    const hash = param === 'page' ? '' : `#${param}`;

    return `${path}${query.size > 0 ? `?${query}` : ''}${hash}`;
}

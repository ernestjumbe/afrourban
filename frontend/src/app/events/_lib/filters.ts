import { CATEGORIES, categoryLabel } from './schemas';

type Param = string | string[] | undefined;

/** What `/events` is narrowed to, as it stands in the address. Empty strings mean everything. */
export type EventFilters = { topic: string; place: string };

export const ONLINE = 'online';

/** A place as one value: `Leeds|United Kingdom`, or `|United Kingdom` for the whole country. */
export function placeValue(country: string, city = ''): string {
    return `${city}|${country}`;
}

function splitPlace(place: string): { city: string; country: string } {
    const [city = '', country = ''] = place.split('|');

    return { city, country };
}

const first = (value: Param) => (Array.isArray(value) ? value[0] : value)?.trim() ?? '';

/** Read `?topic=` and `?place=`. A value the page never offers counts as no filter. */
export function parseEventFilters(params: { topic?: Param; place?: Param }): EventFilters {
    const topic = first(params.topic);
    const place = first(params.place);

    return {
        topic: CATEGORIES.some(([value]) => value === topic) ? topic : '',
        place: place === ONLINE || splitPlace(place).country ? place : '',
    };
}

/** The filters as Django's query values. */
export function filterQuery({ topic, place }: EventFilters): Record<string, string> {
    const { city, country } = splitPlace(place);

    return {
        ...(topic ? { category: topic } : {}),
        ...(place === ONLINE ? { location_type: 'web' } : place ? { country, ...(city ? { city } : {}) } : {}),
    };
}

export function placeLabel(place: string): string {
    const { city, country } = splitPlace(place);

    return place === ONLINE ? 'Online' : [city, country].filter(Boolean).join(', ');
}

/** The filters in words, such as `Music, Leeds, United Kingdom`. */
export function filterLabel({ topic, place }: EventFilters): string {
    return [topic && categoryLabel(topic), place && placeLabel(place)].filter(Boolean).join(', ');
}

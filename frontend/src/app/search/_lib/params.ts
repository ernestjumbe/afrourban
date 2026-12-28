import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';
import { parsePage } from '@/lib/pagination';

/*
 * The search as it stands in the address of `/search`, and what follows from it:
 * which days it covers, which content types can match, and what to ask Django.
 */

type Param = string | string[] | undefined;

export const WORDS_MAX_LENGTH = 100;
export const PLACE_MAX_LENGTH = 200;
export const ONLINE = 'online';

/** Choices of the "When" field. `custom` uses the from and to dates. */
export const DATE_CHOICES = [
    { value: 'today', label: 'Today' },
    { value: 'weekend', label: 'This weekend' },
    { value: '7-days', label: 'Next 7 days' },
    { value: '30-days', label: 'Next 30 days' },
    { value: 'custom', label: 'Choose dates' },
] as const;

export type DateChoice = (typeof DATE_CHOICES)[number]['value'];

/** Content types, in the order they are shown. */
export const SEARCH_TYPES = ['events', 'brand-spaces', 'quizzes', 'people'] as const;

export type SearchType = (typeof SEARCH_TYPES)[number];

/** The types that are open. Without events and Brand Spaces nothing has a place or a date, so those are no part of a search. */
const OPEN_TYPES: readonly SearchType[] = EVENTS_AND_BRAND_SPACES_ENABLED ? SEARCH_TYPES : ['quizzes', 'people'];

/** What people read for each type. "Brand Space" is a name, so it has capitals inside a sentence too. */
export const TYPE_NAMES: Record<SearchType, { heading: string; inSentence: string }> = {
    events: { heading: 'Events', inSentence: 'events' },
    'brand-spaces': { heading: 'Brand Spaces', inSentence: 'Brand Spaces' },
    quizzes: { heading: 'Quizzes', inSentence: 'quizzes' },
    people: { heading: 'People', inSentence: 'people' },
};

/** Empty strings mean not set. */
export type SearchParams = {
    q: string;
    place: string;
    date: DateChoice | '';
    /** `YYYY-MM-DD`, only with `date: 'custom'`. */
    from: string;
    to: string;
    type: SearchType | '';
    page: number;
};

export type RawSearchParams = Partial<Record<keyof SearchParams, Param>>;

const first = (value: Param) => (Array.isArray(value) ? value[0] : value)?.trim() ?? '';

function limited(value: Param, maxLength: number): string {
    const text = first(value);

    return text.length <= maxLength ? text : '';
}

/** A real calendar day, or an empty string. */
function day(value: Param): string {
    const text = first(value);

    // Django has no year 0.
    if (!/^\d{4}-\d{2}-\d{2}$/.test(text) || text.startsWith('0000')) {
        return '';
    }

    const time = Date.parse(`${text}T00:00:00Z`);

    // Some engines turn 31 February into 3 March.
    return !Number.isNaN(time) && isoDay(time) === text ? text : '';
}

/** Read the address. An invalid value counts as not set. */
export function parseSearchParams(raw: RawSearchParams): SearchParams {
    const choice = (EVENTS_AND_BRAND_SPACES_ENABLED && DATE_CHOICES.find(({ value }) => value === first(raw.date))?.value) || '';
    const from = choice === 'custom' ? day(raw.from) : '';
    const to = choice === 'custom' ? day(raw.to) : '';

    return {
        q: limited(raw.q, WORDS_MAX_LENGTH),
        place: EVENTS_AND_BRAND_SPACES_ENABLED ? limited(raw.place, PLACE_MAX_LENGTH) : '',
        date: choice === 'custom' && !from && !to ? '' : choice,
        from,
        to,
        type: OPEN_TYPES.find((type) => type === first(raw.type)) ?? '',
        page: parsePage(raw.page),
    };
}

/** Whether there is anything to search for. A type alone is not a search. */
export function hasCriteria({ q, place, date }: SearchParams): boolean {
    return Boolean(q || place || date);
}

const DAY_MS = 24 * 60 * 60 * 1000;

function isoDay(time: number): string {
    return new Date(time).toISOString().slice(0, 10);
}

/** First and last day where the event is, both included. An empty string means no limit on that side. */
export type SearchDates = { from: string; to: string };

/** The days of the search, null when no date is set, or an error when they are the wrong way round. */
export function searchDates({ date, from, to }: SearchParams, now: Date): SearchDates | { error: string } | null {
    // The server does not know the reader's time zone, so "today" is the day in UTC.
    const today = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
    const days = (start: number, end: number) => ({ from: isoDay(today + start * DAY_MS), to: isoDay(today + end * DAY_MS) });

    switch (date) {
        case '':
            return null;
        case 'today':
            return days(0, 0);
        case 'weekend': {
            const untilSunday = (7 - now.getUTCDay()) % 7;

            return days(Math.max(untilSunday - 1, 0), untilSunday);
        }
        case '7-days':
            return days(0, 6);
        case '30-days':
            return days(0, 29);
        case 'custom':
            return from && to && to < from ? { error: 'The end date is before the start date.' } : { from, to };
    }
}

/** Django finds nobody without a word of this length. */
const PEOPLE_WORD_MIN_LENGTH = 2;

/** The types that can match, and a sentence that explains why the others are not shown. */
export function searchableTypes({ q, place, date }: SearchParams): { types: readonly SearchType[]; note: string } {
    if (date) {
        return { types: ['events'], note: 'Only events have a date, so Brand Spaces, quizzes and people are not shown.' };
    }

    if (place) {
        return { types: ['events', 'brand-spaces'], note: 'Quizzes and people have no place, so they are not shown.' };
    }

    if (!q.split(/\s+/).some((word) => word.length >= PEOPLE_WORD_MIN_LENGTH)) {
        return {
            types: OPEN_TYPES.filter((type) => type !== 'people'),
            note: `People are only found by a word of at least ${PEOPLE_WORD_MIN_LENGTH} letters.`,
        };
    }

    return { types: OPEN_TYPES, note: '' };
}

/** The one type to list in full, or null to show some of each. A type that cannot match counts as not chosen. */
export function chosenType(params: SearchParams): SearchType | null {
    const { types } = searchableTypes(params);

    return types.length === 1 ? types[0]! : (types.find((type) => type === params.type) ?? null);
}

/** The values of the search without the page, for links and forms that keep it. */
export function searchFilters({ q, place, date, from, to, type }: SearchParams): Record<string, string> {
    return { q, place, date, from, to, type };
}

/** Link to the same search with changes. It opens on page 1 unless a page is given. */
export function searchHref(params: SearchParams, changes: Partial<SearchParams> = {}): string {
    const { page, ...filters } = { ...params, page: 1, ...changes };
    const query = new URLSearchParams(Object.entries(filters).filter(([, value]) => value));

    if (page > 1) {
        query.set('page', String(page));
    }

    return query.size > 0 ? `/search?${query}` : '/search';
}

type RequestOptions = { page: number; pageSize: number; dates: SearchDates | null };

const LIST_PATHS: Record<SearchType, string> = { events: '/events/', 'brand-spaces': '/organizations/', quizzes: '/quizzes/', people: '/members/' };

/** The Django list request for one type. Events come soonest first, Brand Spaces by name, quizzes newest first,
 * and people you follow before others. */
export function searchRequest(type: SearchType, { q, place }: SearchParams, { page, pageSize, dates }: RequestOptions): string {
    const query = new URLSearchParams({
        ...(type === 'brand-spaces' ? { ordering: 'name' } : {}),
        ...(q ? { search: q } : {}),
        ...(place && (type === 'events' || type === 'brand-spaces') ? { place } : {}),
        ...(type === 'events' && dates?.from ? { date_from: dates.from } : {}),
        ...(type === 'events' && dates?.to ? { date_to: dates.to } : {}),
        page: String(page),
        page_size: String(pageSize),
    });

    return `${LIST_PATHS[type]}?${query}`;
}

const LONG_DAY = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
const longDay = (value: string) => LONG_DAY.format(new Date(`${value}T00:00:00Z`));

function describeDate({ date, from, to }: SearchParams): string {
    switch (date) {
        case '':
            return '';
        case 'today':
            return 'today';
        case 'weekend':
            return 'this weekend';
        case '7-days':
            return 'in the next 7 days';
        case '30-days':
            return 'in the next 30 days';
        case 'custom':
            if (from && to) {
                return from === to ? `on ${longDay(from)}` : `from ${longDay(from)} to ${longDay(to)}`;
            }

            return from ? `from ${longDay(from)}` : `until ${longDay(to)}`;
    }
}

export function isOnline(place: string): boolean {
    return place.toLowerCase() === ONLINE;
}

const LIST = new Intl.ListFormat('en-GB', { type: 'conjunction' });

/** The search in words, such as `“jollof” in Leeds this weekend` or `Events and Brand Spaces in Ghana`. */
export function describeSearch(params: SearchParams): string {
    const { q, place } = params;
    const chosen = chosenType(params);
    const shown = chosen ? [chosen] : searchableTypes(params).types;
    const types = LIST.format(shown.map((type) => TYPE_NAMES[type].inSentence));

    return [q ? `“${q}”` : types.charAt(0).toUpperCase() + types.slice(1), place && (isOnline(place) ? 'online' : `in ${place}`), describeDate(params)].filter(Boolean).join(' ');
}

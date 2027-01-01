import { pageHref } from '@/lib/pagination';

import { difficultyLabel, type QuizFilterOptions } from './schemas';

type Param = string | string[] | undefined;

export const QUIZZES_PATH = '/quizzes';
export const WORDS_MAX_LENGTH = 100;

export const DIFFICULTIES = ['easy', 'intermediate', 'difficult'] as const;

/** The number of questions in one round. Django filters by the same limits (`QuizLength`). */
export const LENGTHS = [
    { value: 'short', label: 'Short, up to 5 questions', most: 5 },
    { value: 'medium', label: 'Medium, 6 to 10 questions', most: 10 },
    { value: 'long', label: 'Long, 11 questions or more', most: Infinity },
] as const;

export type QuizLength = (typeof LENGTHS)[number]['value'];

export const quizLength = (questions: number): QuizLength => LENGTHS.find(({ most }) => questions <= most)?.value ?? 'long';

/** What `/quizzes` is narrowed to, as it stands in the address. Empty strings mean everything. */
export type QuizFilters = {
    q: string;
    topic: string;
    /** A country as two capitals (`GH`), or the code of a region (`west-africa`). */
    place: string;
    difficulty: string;
    length: string;
    period: string;
    /** `1` for quizzes the member has not played yet. */
    new: string;
    /** Any other tag. Only links set it. */
    tag: string;
};

const NO_FILTERS: QuizFilters = { q: '', topic: '', place: '', difficulty: '', length: '', period: '', new: '', tag: '' };

const COUNTRY = /^[A-Z]{2}$/;
/** Longer than a country code, so that `gh` is neither. */
const REGION = /^[a-z0-9][a-z0-9-]{2,}$/;
const SLUG = /^[a-z0-9][a-z0-9_-]*$/;

const first = (value: Param) => (Array.isArray(value) ? value[0] : value)?.trim() ?? '';

const matching = (value: Param, pattern: RegExp) => (pattern.test(first(value)) ? first(value) : '');

const oneOf = (value: Param, values: readonly string[]) => (values.includes(first(value)) ? first(value) : '');

/** Read the address. A value with the wrong form counts as not set. */
export function parseQuizFilters(params: Partial<Record<keyof QuizFilters, Param>>): QuizFilters {
    const words = first(params.q);

    return {
        q: words.length <= WORDS_MAX_LENGTH ? words : '',
        topic: matching(params.topic, SLUG),
        place: matching(params.place, COUNTRY) || matching(params.place, REGION),
        difficulty: oneOf(params.difficulty, DIFFICULTIES),
        length: oneOf(
            params.length,
            LENGTHS.map(({ value }) => value),
        ),
        period: matching(params.period, SLUG),
        new: oneOf(params.new, ['1']),
        tag: matching(params.tag, SLUG),
    };
}

/** The filters as Django's query. Topic, period and tag are all tags there, and a quiz must have every one. */
export function quizListQuery(filters: QuizFilters, page: number): string {
    const { q, place, difficulty, length } = filters;
    const tags = [filters.topic, filters.period, filters.tag].filter(Boolean).join(',');

    return new URLSearchParams({
        page: String(page),
        ...(q ? { search: q } : {}),
        ...(tags ? { tags } : {}),
        ...(place ? { [COUNTRY.test(place) ? 'country' : 'region']: place } : {}),
        ...(difficulty ? { difficulty } : {}),
        ...(length ? { length } : {}),
        ...(filters.new ? { not_played: 'true' } : {}),
    }).toString();
}

/** The filters as values of the address, for the previous and next links. */
export function quizFilterValues(filters: QuizFilters): Record<string, string> {
    return { ...filters };
}

/** Link to page 1 of the quizzes with these filters, and no others. */
export function quizFiltersHref(filters: Partial<QuizFilters>): string {
    return pageHref(QUIZZES_PATH, 1, quizFilterValues({ ...NO_FILTERS, ...filters }));
}

export function hasFilters(filters: QuizFilters): boolean {
    return Object.values(filters).some(Boolean);
}

const COUNTRY_NAMES = new Intl.DisplayNames('en-GB', { type: 'region' });

/** `before-1500` as `Before 1500`, for a tag that Django did not name. */
function nameFromSlug(slug: string): string {
    const words = slug.replace(/[-_]+/g, ' ').trim();

    return words.charAt(0).toUpperCase() + words.slice(1);
}

type Named = { slug: string; name: string }[] | undefined;

/** A chosen tag in words. */
export const tagName = (slug: string, choices: Named) => choices?.find((choice) => choice.slug === slug)?.name ?? nameFromSlug(slug);

/** A chosen place in words. */
export function placeName(place: string, options: QuizFilterOptions | null): string {
    const known = [...(options?.countries ?? []), ...(options?.regions ?? [])].find(({ code }) => code === place);

    if (known) {
        return known.name;
    }

    // Every word of a region is a name: West Africa.
    return COUNTRY.test(place) ? (COUNTRY_NAMES.of(place) ?? place) : place.split('-').map(nameFromSlug).join(' ');
}

/** The name of the tag that a link set, for "Tagged: Football". */
export function chosenTagName({ tag }: QuizFilters, options: QuizFilterOptions | null): string {
    return tagName(tag, options?.tags);
}

/** The codes of a place and of everything inside it: Ghana for West Africa and for Africa. */
export function placesWithin(place: string, options: QuizFilterOptions | null): string[] {
    if (!place) {
        return [];
    }

    const { regions, countries } = options ?? { regions: [], countries: [] };
    const isInside = (region: string | null): boolean =>
        region !== null && (region === place || isInside(regions.find(({ code }) => code === region)?.parent ?? null));

    return [place, ...[...regions.filter(({ parent }) => isInside(parent)), ...countries.filter(({ region }) => isInside(region))].map(({ code }) => code)];
}

/** The filters in words, such as `“highlife”, Music, Ghana, easy`. `options` is null when the choices could not be loaded. */
export function filtersLabel(filters: QuizFilters, options: QuizFilterOptions | null): string {
    return [
        filters.q && `“${filters.q}”`,
        filters.topic && tagName(filters.topic, options?.topics),
        filters.place && placeName(filters.place, options),
        filters.difficulty && difficultyLabel(filters.difficulty).toLowerCase(),
        filters.length,
        filters.period && tagName(filters.period, options?.periods),
        filters.new && 'not played yet',
        filters.tag && chosenTagName(filters, options),
    ]
        .filter(Boolean)
        .join(', ');
}

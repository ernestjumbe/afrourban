import { describe, expect, it } from 'vitest';

import {
    chosenType,
    describeSearch,
    hasCriteria,
    parseSearchParams,
    searchableTypes,
    searchDates,
    searchHref,
    searchRequest,
} from '@/app/search/_lib/params';

const empty = { q: '', place: '', date: '', from: '', to: '', type: '', page: 1 };

describe('parseSearchParams', () => {
    it('reads, trims and takes the first of repeated values', () => {
        expect(parseSearchParams({ q: [' jollof ', 'other'], place: 'Leeds', date: 'weekend', type: 'events', page: '2' })).toEqual({
            ...empty,
            q: 'jollof',
            place: 'Leeds',
            date: 'weekend',
            type: 'events',
            page: 2,
        });
    });

    it('counts invalid values as not set', () => {
        expect(parseSearchParams({})).toEqual(empty);
        expect(
            parseSearchParams({ q: 'x'.repeat(101), place: 'x'.repeat(201), date: 'someday', from: '2027-01-01', type: 'places', page: '-1' }),
        ).toEqual(empty);
        expect(parseSearchParams({ q: 'x'.repeat(100) }).q).toHaveLength(100);
    });

    it('uses from and to only with chosen dates', () => {
        expect(parseSearchParams({ date: 'today', from: '2027-01-01' })).toEqual({ ...empty, date: 'today' });
        expect(parseSearchParams({ date: 'custom', from: '2027-01-01', to: '2027-02-31' })).toEqual({
            ...empty,
            date: 'custom',
            from: '2027-01-01',
        });
        expect(hasCriteria(parseSearchParams({ date: 'custom', from: '0000-01-01', to: '1 May' }))).toBe(false);
    });
});

describe('searchDates', () => {
    const on = (date: string, now: string) => searchDates({ ...empty, date } as never, new Date(now));

    it.each([
        ['today', '2027-01-06T23:59:00Z', '2027-01-06', '2027-01-06'],
        ['weekend', '2027-01-06T10:00:00Z', '2027-01-09', '2027-01-10'],
        ['weekend', '2027-01-09T10:00:00Z', '2027-01-09', '2027-01-10'],
        ['weekend', '2027-01-10T10:00:00Z', '2027-01-10', '2027-01-10'],
        ['weekend', '2027-01-04T00:00:00Z', '2027-01-09', '2027-01-10'],
        ['7-days', '2026-12-31T10:00:00Z', '2026-12-31', '2027-01-06'],
        ['30-days', '2026-12-31T10:00:00Z', '2026-12-31', '2027-01-29'],
    ])('%s on %s is %s to %s', (date, now, from, to) => {
        expect(on(date, now)).toEqual({ from, to });
    });

    it('takes chosen dates with one or both sides, and refuses reversed ones', () => {
        const custom = (from: string, to: string) => searchDates({ ...empty, date: 'custom', from, to } as never, new Date());

        expect(custom('2027-01-10', '')).toEqual({ from: '2027-01-10', to: '' });
        expect(custom('2027-01-10', '2027-01-10')).toEqual({ from: '2027-01-10', to: '2027-01-10' });
        expect(custom('2027-01-10', '2027-01-09')).toEqual({ error: 'The end date is before the start date.' });
        expect(on('', '2027-01-06T10:00:00Z')).toBeNull();
    });
});

describe('content types', () => {
    it('leaves out types that cannot match, and says why', () => {
        expect(searchableTypes(parseSearchParams({ q: 'am' }))).toEqual({ types: ['events', 'brand-spaces', 'quizzes', 'people'], note: '' });
        expect(searchableTypes(parseSearchParams({ place: 'Leeds' })).types).toEqual(['events', 'brand-spaces']);
        expect(searchableTypes(parseSearchParams({ place: 'Leeds', date: 'today' }))).toEqual({
            types: ['events'],
            note: 'Only events have a date, so Brand Spaces, quizzes and people are not shown.',
        });
        expect(searchableTypes(parseSearchParams({ q: 'amara', place: 'Leeds' })).note).toBe('Quizzes and people have no place, so they are not shown.');
    });

    it.each(['a', 'a b', 'é'])('needs a word of two letters to find people: %s', (q) => {
        expect(searchableTypes(parseSearchParams({ q }))).toEqual({
            types: ['events', 'brand-spaces', 'quizzes'],
            note: 'People are only found by a word of at least 2 letters.',
        });
    });

    it('ignores a chosen type that cannot match', () => {
        expect(chosenType(parseSearchParams({ q: 'a', type: 'quizzes' }))).toBe('quizzes');
        expect(chosenType(parseSearchParams({ place: 'Leeds', type: 'quizzes' }))).toBeNull();
        expect(chosenType(parseSearchParams({ date: 'today', type: 'quizzes' }))).toBe('events');
    });
});

describe('links and requests', () => {
    const params = parseSearchParams({ q: 'jollof & rice', place: 'Leeds', type: 'events', page: '3' });

    it('keeps the search, drops empty values and goes back to page 1', () => {
        expect(searchHref(params)).toBe('/search?q=jollof+%26+rice&place=Leeds&type=events');
        expect(searchHref(params, { type: '' })).toBe('/search?q=jollof+%26+rice&place=Leeds');
        expect(searchHref(params, { page: 2 })).toBe('/search?q=jollof+%26+rice&place=Leeds&type=events&page=2');
        expect(searchHref(parseSearchParams({}))).toBe('/search');
    });

    it('asks each list only for what it knows', () => {
        const options = { page: 1, pageSize: 4, dates: { from: '2027-01-01', to: '' } };

        expect(searchRequest('events', params, options)).toBe(
            '/events/?search=jollof+%26+rice&place=Leeds&date_from=2027-01-01&page=1&page_size=4',
        );
        expect(searchRequest('brand-spaces', params, options)).toBe(
            '/organizations/?ordering=name&search=jollof+%26+rice&place=Leeds&page=1&page_size=4',
        );
        expect(searchRequest('quizzes', params, options)).toBe('/quizzes/?search=jollof+%26+rice&page=1&page_size=4');
        expect(searchRequest('people', params, options)).toBe('/members/?search=jollof+%26+rice&page=1&page_size=4');
    });
});

it('takes the old and any unknown type as all types', () => {
    for (const type of ['businesses', 'organizations', 'x']) {
        expect(parseSearchParams({ q: 'music', type }).type).toBe('');
    }
});

it.each([
    [{ q: 'jollof', place: 'Leeds', date: 'weekend' }, '“jollof” in Leeds this weekend'],
    [{ place: 'Online', date: '7-days' }, 'Events online in the next 7 days'],
    [{ date: 'custom', from: '2027-01-10' }, 'Events from 10 January 2027'],
    [{ date: 'custom', to: '2027-01-10' }, 'Events until 10 January 2027'],
    [{ date: 'custom', from: '2027-01-10', to: '2027-02-01' }, 'Events from 10 January 2027 to 1 February 2027'],
    [{ date: 'custom', from: '2027-01-10', to: '2027-01-10' }, 'Events on 10 January 2027'],
    [{ place: 'Ghana' }, 'Events and Brand Spaces in Ghana'],
    [{ place: 'Ghana', type: 'brand-spaces' }, 'Brand Spaces in Ghana'],
])('describes %o', (raw, words) => {
    expect(describeSearch(parseSearchParams(raw))).toBe(words);
});

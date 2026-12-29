import { describe, expect, it } from 'vitest';

import { filtersLabel, hasFilters, parseQuizFilters, placesWithin, quizFiltersHref, quizFilterValues, quizListQuery } from '@/app/quizzes/_lib/filters';
import { quizFacts, type Quiz, type QuizFilterOptions } from '@/app/quizzes/_lib/schemas';
import { pageHref } from '@/lib/pagination';
import { quizTopic } from '@/lib/topics';

const none = { q: '', topic: '', place: '', difficulty: '', length: '', period: '', new: '', tag: '' };
const all = { q: 'high life', topic: 'music', place: 'GH', difficulty: 'easy', length: 'short', period: 'before-1500', new: '1', tag: 'football' };

const options: QuizFilterOptions = {
    topics: [{ name: 'Music', slug: 'music', colour: 'music' }],
    periods: [{ name: 'Before 1500', slug: 'before-1500' }],
    tags: [{ name: 'Women’s football', slug: 'football' }],
    regions: [{ code: 'west-africa', name: 'West Africa', parent: 'africa' }],
    countries: [{ code: 'GH', name: 'Ghana', region: 'west-africa' }],
};

describe('reading the address', () => {
    it('reads every value', () => {
        expect(parseQuizFilters(all)).toEqual(all);
        expect(parseQuizFilters({ ...all, place: 'west-africa' }).place).toBe('west-africa');
        expect(parseQuizFilters({})).toEqual(none);
    });

    it('counts a value with the wrong form as not set', () => {
        const wrong = { q: 'a'.repeat(101), topic: 'Music!', place: 'gh', difficulty: 'hard', length: '5', period: 'a,b', new: 'true', tag: '../x' };

        expect(parseQuizFilters(wrong)).toEqual(none);
        expect(hasFilters(parseQuizFilters(wrong))).toBe(false);
        expect(parseQuizFilters({ place: 'GHA' }).place).toBe('');
    });

    it('trims, and takes the first of a repeated value', () => {
        expect(parseQuizFilters({ q: '  highlife ', topic: ['music', 'food'] })).toEqual({ ...none, q: 'highlife', topic: 'music' });
    });
});

describe('asking Django', () => {
    it('sends topic, period and tag together', () => {
        expect(quizListQuery(parseQuizFilters(all), 2)).toBe(
            'page=2&search=high+life&tags=music%2Cbefore-1500%2Cfootball&country=GH&difficulty=easy&length=short&not_played=true',
        );
    });

    it('tells a region from a country, and sends nothing that is not set', () => {
        expect(quizListQuery({ ...none, place: 'west-africa' }, 1)).toBe('page=1&region=west-africa');
        expect(quizListQuery(none, 1)).toBe('page=1');
    });
});

describe('links', () => {
    it('keeps only the filters that it gets, on page 1', () => {
        expect(quizFiltersHref({ tag: 'football' })).toBe('/quizzes?tag=football');
        expect(quizFiltersHref({ ...parseQuizFilters(all), tag: '' })).toBe(
            '/quizzes?q=high+life&topic=music&place=GH&difficulty=easy&length=short&period=before-1500&new=1',
        );
        expect(quizFiltersHref({})).toBe('/quizzes');
    });

    it('keeps the filters on another page', () => {
        expect(pageHref('/quizzes', 3, quizFilterValues({ ...none, topic: 'music' }))).toBe('/quizzes?topic=music&page=3');
    });
});

it('names the filters, also when Django does not', () => {
    expect(filtersLabel(all, options)).toBe('“high life”, Music, Ghana, easy, short, Before 1500, not played yet, Women’s football');
    expect(filtersLabel(all, null)).toBe('“high life”, Music, Ghana, easy, short, Before 1500, not played yet, Football');
    expect(filtersLabel({ ...none, place: 'west-africa' }, null)).toBe('West Africa');
    expect(filtersLabel({ ...none, place: 'XX' }, options)).toBe('XX');
});

it('finds the places inside a place', () => {
    const africa = { ...options, regions: [{ code: 'africa', name: 'Africa', parent: null }, ...options.regions] };

    expect(placesWithin('africa', africa)).toEqual(['africa', 'west-africa', 'GH']);
    expect(placesWithin('west-africa', africa)).toEqual(['west-africa', 'GH']);
    expect(placesWithin('GH', africa)).toEqual(['GH']);
    expect(placesWithin('GH', null)).toEqual(['GH']);
    expect(placesWithin('', africa)).toEqual([]);
});

const quiz = (changes: Partial<Quiz>): Quiz => ({ id: 1, title: 'Highlife', difficulty: 'easy', question_count: 5, tags: [], ...changes });
const tag = (name: string, kind?: string, colour = '') => ({ id: 1, name, ...(kind ? { kind, colour } : {}) });
const place = (name: string) => ({ code: name, name });

describe('facts', () => {
    it('names topics and places, not periods and other tags', () => {
        const tags = [tag('Before 1500', 'period'), tag('Football', 'other'), tag('Music', 'topic', 'music')];

        expect(quizFacts(quiz({ tags, countries: [place('Ghana')], regions: [] }))).toBe('Music quiz, Ghana, easy, 5 questions');
        expect(quizFacts(quiz({ tags, countries: [place('Ghana')], regions: [place('Caribbean')] }))).toBe('Music quiz, Ghana, Caribbean, easy, 5 questions');
        expect(quizFacts(quiz({ tags, countries: ['Ghana', 'Togo', 'Benin'].map(place), regions: [place('Caribbean')] }))).toBe('Music quiz, 4 places, easy, 5 questions');
    });

    it('names the place that was asked for when there are many', () => {
        const many = quiz({ countries: ['Benin', 'Ghana', 'Togo'].map(place), regions: [place('Caribbean')] });

        expect(quizFacts(many, ['west-africa', 'Ghana', 'Togo'])).toBe('Quiz, Ghana and 3 more places, easy, 5 questions');
        expect(quizFacts(many, ['Kenya'])).toBe('Quiz, 4 places, easy, 5 questions');
        expect(quizFacts(quiz({ countries: ['Benin', 'Ghana'].map(place) }), ['Ghana'])).toBe('Quiz, Benin, Ghana, easy, 5 questions');
    });

    it('names every tag of an older backend', () => {
        expect(quizFacts(quiz({ tags: [tag('Music'), tag('Football')] }))).toBe('Music, Football quiz, easy, 5 questions');
        expect(quizFacts(quiz({ question_count: 1 }))).toBe('Quiz, easy, 1 question');
    });
});

describe('colour', () => {
    it('comes from the first topic that has one', () => {
        expect(quizTopic([tag('Football', 'other'), tag('General', 'topic'), tag('Style', 'topic', 'style'), tag('Food', 'topic', 'food')])).toBe('topic-style');
        expect(quizTopic([tag('General', 'topic')])).toBe('topic-none');
        expect(quizTopic([tag('Sound', 'topic', 'purple')])).toBe('topic-none');
        expect(quizTopic([])).toBe('topic-none');
    });

    it('uses names only for an older backend', () => {
        expect(quizTopic([tag('Football'), tag('History')])).toBe('topic-history');
        // Staff say what is a topic now.
        expect(quizTopic([tag('History', 'other')])).toBe('topic-none');
    });
});

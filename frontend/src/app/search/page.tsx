import type { ReactNode } from 'react';
import Link from 'next/link';

import { KindRows } from '@/app/brand-spaces/_components/KindRows';
import { WeekLoom } from '@/app/events/_components/WeekLoom';
import { weaveWeeks } from '@/app/events/_lib/weeks';
import { QuizBlocks } from '@/app/quizzes/_components/QuizBlocks';
import { CollapsibleForm } from '@/components/collapsible-form';
import { ListIntro, ListPage, ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';
import { pageMetadata } from '@/lib/share/metadata';
import { sharePage } from '@/lib/share/pages';

import { PeopleRows } from './_components/PeopleRows';
import { ResultSections } from './_components/ResultSections';
import { SearchForm } from './_components/SearchForm';
import { TypeFilter } from './_components/TypeFilter';
import {
    chosenType,
    describeSearch,
    hasCriteria,
    parseSearchParams,
    searchableTypes,
    searchDates,
    searchFilters,
    searchHref,
    TYPE_NAMES,
    type RawSearchParams,
    type SearchParams,
    type SearchType,
} from './_lib/params';
import { eventsWithoutCountry } from './_lib/places';
import { isUnknownPlace, loadPlaces, loadResults, type SearchResults } from './_lib/results';

export const metadata = pageMetadata('search', {
    // Results need an account, so there is nothing here for a search engine.
    robots: { index: false },
});

/** Says that nothing was found, and what to change. */
function nothingFound(params: SearchParams, type: SearchType | null): string {
    const changes = [params.q && 'other words', params.place && 'another place', params.date && 'other dates'].filter(Boolean);

    return [
        type ? `No ${TYPE_NAMES[type].inSentence} found.` : 'Nothing found.',
        `Try ${changes.join(' or ')}${changes.length > 1 ? ', or search with less' : ''}.`,
        params.date ? 'Events that have ended are not included.' : '',
    ]
        .filter(Boolean)
        .join(' ');
}

type OneTypeProps = { type: SearchType; params: SearchParams; results: SearchResults; title: string; body: string; aside: ReactNode };

/** Every result of one type, a page at a time, drawn as on that type's own page. */
function OneType({ type, params, results, title, body, aside }: OneTypeProps) {
    const shared = {
        title,
        body,
        path: '/search',
        page: params.page,
        filters: searchFilters(params),
        aside,
        // The line under the title says it.
        empty: <></>,
    };

    if (type === 'events' && results.events) {
        return (
            <ListPage
                {...shared}
                result={results.events}
                renderItems={(events) =>
                    weaveWeeks(eventsWithoutCountry(params.place, events)).map((week) => <WeekLoom key={week.id} week={week} />)
                }
            />
        );
    }

    if (type === 'brand-spaces' && results['brand-spaces']) {
        return <ListPage {...shared} result={results['brand-spaces']} renderItems={(businesses) => <KindRows businesses={businesses} />} />;
    }

    if (type === 'people' && results.people) {
        return <ListPage {...shared} result={results.people} renderItems={(people) => <PeopleRows people={people} />} />;
    }

    return results.quizzes ? (
        <ListPage {...shared} result={results.quizzes} renderItems={(quizzes) => <QuizBlocks quizzes={quizzes} />} />
    ) : null;
}

/** `/search`: events, Brand Spaces, quizzes and people by word, place and date, for signed-in users. */
export default async function SearchPage({ searchParams }: { searchParams: Promise<RawSearchParams> }) {
    const params = parseSearchParams(await searchParams);

    if (!(await readAccessToken())) {
        return (
            <ListSignIn
                title="Search"
                body={EVENTS_AND_BRAND_SPACES_ENABLED ? 'Log in to search events, Brand Spaces, quizzes and people.' : 'Log in to search quizzes and people.'}
                path={searchHref(params, { page: params.page })}
            />
        );
    }

    const dates = searchDates(params, new Date());
    const datesError = dates && 'error' in dates ? dates.error : undefined;
    const isSearch = hasCriteria(params) && !datesError;
    const [places, results] = await Promise.all([
        loadPlaces(),
        isSearch ? loadResults(params, dates && !('error' in dates) ? dates : null) : ({} as SearchResults),
    ]);
    const placeError = isUnknownPlace(results)
        ? `We do not know a place called “${params.place}”. Check the spelling, or try the nearest larger town.`
        : undefined;
    const form = <SearchForm params={params} places={places} placeError={placeError} datesError={datesError} />;

    if (!isSearch || placeError) {
        return (
            <div className="list-page">
                <ListIntro title="Search" body={sharePage('search').description} aside={form} />
                {hasCriteria(params) ? null : (
                    <nav aria-label="Browse everything" className="empty-page__actions">
                        {EVENTS_AND_BRAND_SPACES_ENABLED ? (
                            <>
                                <Link href="/events" className="btn btn-line">
                                    All events
                                </Link>
                                <Link href="/brand-spaces" className="btn btn-line">
                                    All Brand Spaces
                                </Link>
                            </>
                        ) : null}
                        <Link href="/quizzes" className="btn btn-line">
                            All quizzes
                        </Link>
                    </nav>
                )}
            </div>
        );
    }

    const { types, note } = searchableTypes(params);
    const current = chosenType(params);
    const counts = types.map((type) => {
        const result = results[type];

        return { type, count: result?.ok ? result.data.count : null };
    });
    const hasResults = counts.some(({ count }) => count !== 0);
    const isEmpty = current ? counts.find(({ type }) => type === current)?.count === 0 : !hasResults;
    const title = describeSearch(params);
    // Without results from any type, it is not about the chosen one.
    const body = [isEmpty ? nothingFound(params, hasResults ? current : null) : '', note].filter(Boolean).join(' ');
    const aside = (
        <>
            {isEmpty ? form : <CollapsibleForm search={searchHref(params)} label="Change search">{form}</CollapsibleForm>}
            {hasResults && types.length > 1 ? <TypeFilter params={params} counts={counts} current={current} /> : null}
        </>
    );

    if (current) {
        return (
            <div className="search-results">
                <OneType type={current} params={params} results={results} title={title} body={body} aside={aside} />
            </div>
        );
    }

    return (
        <div className="search-results">
            <div className="list-page">
                <ListIntro title={title} body={body} aside={aside} />
                {isEmpty ? null : <ResultSections params={params} results={results} />}
            </div>
        </div>
    );
}

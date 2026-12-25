import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import Link from 'next/link';

import { KindRows } from '@/app/businesses/_components/KindRows';
import { WeekLoom } from '@/app/events/_components/WeekLoom';
import { weaveWeeks } from '@/app/events/_lib/weeks';
import { QuizBlocks } from '@/app/quizzes/_components/QuizBlocks';
import { ListIntro, ListPage, ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';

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
    type RawSearchParams,
    type SearchParams,
    type SearchType,
} from './_lib/params';
import { isUnknownPlace, loadPlaces, loadResults, type SearchResults } from './_lib/results';

export const metadata: Metadata = {
    title: 'Search',
    description: 'Find events, businesses and quizzes by word, place or date.',
    // Results need an account, so there is nothing here for a search engine.
    robots: { index: false },
};

/** What the search found nothing for, and what to change. */
function NothingFound({ params }: { params: SearchParams }) {
    const changes = [params.q && 'other words', params.place && 'another place', params.date && 'other dates'].filter(Boolean);

    return (
        <p className="reading">
            Nothing found {describeSearch(params)}. Try {changes.join(' or ')}, or remove a filter.
            {params.date ? ' Events that have ended are not included.' : ''}
        </p>
    );
}

/** Every result of one type, a page at a time, drawn as on that type's own page. */
function OneType({ type, params, results, aside }: { type: SearchType; params: SearchParams; results: SearchResults; aside: ReactNode }) {
    const shared = {
        title: 'Search',
        body: `Results ${describeSearch(params)}.`,
        path: '/search',
        page: params.page,
        filters: searchFilters(params),
        aside,
        empty: <NothingFound params={params} />,
    };

    if (type === 'events' && results.events) {
        return (
            <ListPage
                {...shared}
                result={results.events}
                renderItems={(events) => weaveWeeks(events).map((week) => <WeekLoom key={week.id} week={week} />)}
            />
        );
    }

    if (type === 'businesses' && results.businesses) {
        return <ListPage {...shared} result={results.businesses} renderItems={(businesses) => <KindRows businesses={businesses} />} />;
    }

    return results.quizzes ? (
        <ListPage {...shared} result={results.quizzes} renderItems={(quizzes) => <QuizBlocks quizzes={quizzes} />} />
    ) : null;
}

/** `/search`: events, businesses and quizzes by word, place and date, for signed-in users. */
export default async function SearchPage({ searchParams }: { searchParams: Promise<RawSearchParams> }) {
    const params = parseSearchParams(await searchParams);

    if (!(await readAccessToken())) {
        return (
            <ListSignIn
                title="Search"
                body="Log in to search events, businesses and quizzes."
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
                <ListIntro title="Search" body="Find events, businesses and quizzes by word, place or date." aside={form} />
                {hasCriteria(params) ? null : (
                    <nav aria-label="Browse everything" className="empty-page__actions">
                        <Link href="/events" className="btn btn-line">
                            All events
                        </Link>
                        <Link href="/businesses" className="btn btn-line">
                            All businesses
                        </Link>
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
    const aside = (
        <>
            {form}
            {note ? <p className="search-form__message">{note}</p> : null}
            {types.length > 1 ? <TypeFilter params={params} counts={counts} current={current} /> : null}
        </>
    );

    if (current) {
        return <OneType type={current} params={params} results={results} aside={aside} />;
    }

    return (
        <div className="list-page">
            <ListIntro title="Search" body={`Results ${describeSearch(params)}.`} aside={aside} />
            {counts.every(({ count }) => count === 0) ? <NothingFound params={params} /> : <ResultSections params={params} results={results} />}
        </div>
    );
}

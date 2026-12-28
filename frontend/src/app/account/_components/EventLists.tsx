import type { ReactNode } from 'react';

import { EventRows } from '@/app/events/_components/EventRows';
import { EventListSchema, type EventItem } from '@/app/events/_lib/schemas';
import { FormMessage } from '@/components/account/form-message';
import { PageLinks } from '@/components/list-page';
import { djangoGet } from '@/lib/api/django-client';
import { parsePage } from '@/lib/pagination';

const LISTS = [
    { when: 'upcoming', title: 'Coming up' },
    { when: 'past', title: 'Past' },
] as const;

type When = (typeof LISTS)[number]['when'];

/** Each list has its own page number in the address. */
export type EventListsQuery = Partial<Record<When, string | string[]>>;

/** One page of upcoming and one of past events, from an endpoint such as `/events/mine/`. */
export async function loadEventLists(endpoint: string, query: EventListsQuery) {
    return Promise.all(
        LISTS.map(async (list) => {
            const page = parsePage(query[list.when]);

            return { ...list, page, result: await djangoGet(`${endpoint}?when=${list.when}&page=${page}`, EventListSchema) };
        }),
    );
}

type LoadedLists = Awaited<ReturnType<typeof loadEventLists>>;

/** Whether there is nothing at all, so that a page says so once. */
export function hasNoEvents(lists: LoadedLists): boolean {
    return lists.every(({ result }) => result.ok && result.data.count === 0);
}

type EventListsProps = {
    /** Path of the page, for the links to other pages of a list. */
    path: string;
    lists: LoadedLists;
    /** Said when a list is empty. */
    empty: Record<When, string>;
    renderAction: (event: EventItem) => ReactNode;
    /** See `EventRows`. */
    detailLines?: (event: EventItem) => string[];
};

/** "Coming up" and "Past", each with its own pages and an action in every row. */
export function EventLists({ path, lists, empty, renderAction, detailLines }: EventListsProps) {
    // One message is enough when nothing could be loaded.
    const [first] = lists;

    if (first && !first.result.ok && lists.every(({ result }) => !result.ok)) {
        return <FormMessage status="error" message={first.result.message} />;
    }

    // Going to another page of one list keeps the page of the other.
    const pages = Object.fromEntries(lists.filter(({ page }) => page > 1).map(({ when, page }) => [when, String(page)]));

    return lists.map(({ when, title, page, result }) => (
        <section key={when} id={when} aria-labelledby={`${when}-heading`} className="panel people-section">
            <h2 id={`${when}-heading`} className="heading-sm">
                {title}
            </h2>
            {!result.ok ? (
                <FormMessage status="error" message={result.message} />
            ) : (
                <>
                    {result.data.results.length > 0 ? (
                        <EventRows events={result.data.results} renderAction={renderAction} detailLines={detailLines} />
                    ) : (
                        <p className="reading">{result.data.count > 0 ? 'There are no events on this page of the list.' : empty[when]}</p>
                    )}
                    <PageLinks path={path} page={page} filters={pages} param={when} label={title} result={result.data} />
                </>
            )}
        </section>
    ));
}

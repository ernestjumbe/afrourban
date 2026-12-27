import Link from 'next/link';

import { searchHref, type SearchParams, type SearchType } from '../_lib/params';

export const TYPE_NAMES: Record<SearchType, string> = { events: 'Events', businesses: 'Businesses', quizzes: 'Quizzes', people: 'People' };

type TypeFilterProps = {
    params: SearchParams;
    /** The types that can match, with how many do. Null when that is not known. */
    counts: { type: SearchType; count: number | null }[];
    /** The type listed in full, or null for all of them. */
    current: SearchType | null;
};

/** Narrow the results to one content type. Links, so a choice can be shared and opened in a new tab. */
export function TypeFilter({ params, counts, current }: TypeFilterProps) {
    const known = counts.flatMap(({ count }) => count ?? []);
    const choices = [
        // A total that leaves a type out would be wrong.
        { type: null, name: 'All', count: known.length === counts.length ? known.reduce((sum, count) => sum + count, 0) : null },
        // A type without results leads nowhere, but the chosen one has to stay to be seen.
        ...counts.filter(({ type, count }) => count !== 0 || type === current).map(({ type, count }) => ({ type, name: TYPE_NAMES[type], count })),
    ];

    return (
        <nav aria-label="Content type" className="type-filter">
            <ul>
                {choices.map(({ type, name, count }) => (
                    <li key={name}>
                        <Link href={searchHref(params, { type: type ?? '' })} aria-current={type === current ? 'page' : undefined}>
                            {name}
                            {count === null ? null : <span className="type-filter__count"> {count}</span>}
                        </Link>
                    </li>
                ))}
            </ul>
        </nav>
    );
}

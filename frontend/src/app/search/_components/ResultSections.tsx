import type { ReactNode } from 'react';
import Link from 'next/link';

import { organizationTypeLabel, type Organization } from '@/app/account/organizations/_lib/schemas';
import { formatEventWeekday } from '@/app/events/_lib/format';
import { categoryLabel, eventPlace, type EventItem } from '@/app/events/_lib/schemas';
import { QuizBlocks } from '@/app/quizzes/_components/QuizBlocks';
import { FormMessage } from '@/components/account/form-message';
import type { ApiResult } from '@/lib/api/django-client';
import { displayFontClass } from '@/lib/display-font';
import { businessKind, eventTopic, type TopicClass } from '@/lib/topics';

import { searchHref, type SearchParams, type SearchType } from '../_lib/params';
import { businessesWithoutCountry, eventsWithoutCountry } from '../_lib/places';
import type { SearchResults } from '../_lib/results';
import { PeopleRows } from './PeopleRows';
import { TYPE_NAMES } from './TypeFilter';

type RowProps = { href: string; title: string; note: string; topic: TopicClass };

function ResultRow({ href, title, note, topic }: RowProps) {
    return (
        <li className={`row ${topic}`}>
            <span aria-hidden="true" className="row__mark" />
            <Link href={href} className={`row__title block-link ${displayFontClass(title)}`}>
                {title}
            </Link>
            <span className="row__note">{note}</span>
        </li>
    );
}

function eventRow(event: EventItem): RowProps {
    return {
        href: `/events/${event.id}`,
        title: event.title,
        note: [categoryLabel(event.category), formatEventWeekday(event.start_at), eventPlace(event)].filter(Boolean).join(', '),
        topic: eventTopic(event.category),
    };
}

function businessRow(business: Organization): RowProps {
    const { is_online_only, place, physical_address } = business;
    const where = is_online_only ? 'online only' : place ? [...new Set([place.name, place.country])].filter(Boolean).join(', ') : physical_address;

    return {
        href: `/businesses/${business.id}`,
        title: business.name,
        note: [organizationTypeLabel(business.organization_type), where].filter(Boolean).join(', '),
        topic: businessKind(business.organization_type).topic,
    };
}

type SectionProps<T> = {
    type: SearchType;
    params: SearchParams;
    result: ApiResult<{ count: number; results: T[] }> | undefined;
    /** Draws the heading too, for lists that bring their own. */
    renderItems: (items: T[]) => ReactNode;
    hasOwnHeading?: boolean;
};

/** The first few results of one type. Nothing at all when there are none; the reason when it failed. */
function ResultSection<T>({ type, params, result, renderItems, hasOwnHeading = false }: SectionProps<T>) {
    if (!result || (result.ok && result.data.count === 0)) {
        return null;
    }

    const name = TYPE_NAMES[type];

    return (
        <section aria-label={name} className="result-section">
            {result.ok && hasOwnHeading ? null : <h2 className="heading">{name}</h2>}
            {result.ok ? renderItems(result.data.results) : <FormMessage status="error" message={result.message} />}
            {result.ok && result.data.count > result.data.results.length ? (
                <Link href={searchHref(params, { type })} className="text-link text-link--tall result-section__all">
                    See all {result.data.count} {name.toLowerCase()}
                </Link>
            ) : null}
        </section>
    );
}

/** Whether the words are someone's whole name or username. Then that person is most likely who is meant. */
function hasExactPerson(words: string, people: SearchResults['people']): boolean {
    const wanted = words.trim().toLowerCase();

    return Boolean(people?.ok && people.data.results.some(({ name, username }) => [name, username].some((text) => text.toLowerCase() === wanted)));
}

/**
 * Some results of each type. Events and businesses are plain rows with their
 * topic colour; a pattern among mixed items means a quiz, so only quizzes have one.
 * People come last, unless the search is exactly someone's name.
 */
export function ResultSections({ params, results }: { params: SearchParams; results: SearchResults }) {
    const rows = (items: RowProps[]) => (
        <ul className="rows">
            {items.map((item) => (
                <ResultRow key={item.href} {...item} />
            ))}
        </ul>
    );

    const people = <ResultSection type="people" params={params} result={results.people} renderItems={(found) => <PeopleRows people={found} />} />;
    const isPersonFirst = hasExactPerson(params.q, results.people);

    return (
        <>
            {isPersonFirst ? people : null}
            <ResultSection
                type="events"
                params={params}
                result={results.events}
                renderItems={(events) => rows(eventsWithoutCountry(params.place, events).map(eventRow))}
            />
            <ResultSection
                type="businesses"
                params={params}
                result={results.businesses}
                renderItems={(businesses) => rows(businessesWithoutCountry(params.place, businesses).map(businessRow))}
            />
            <ResultSection
                type="quizzes"
                params={params}
                result={results.quizzes}
                hasOwnHeading
                renderItems={(quizzes) => <QuizBlocks quizzes={quizzes} title={TYPE_NAMES.quizzes} />}
            />
            {isPersonFirst ? null : people}
        </>
    );
}

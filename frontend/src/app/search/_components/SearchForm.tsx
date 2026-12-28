import Form from 'next/form';
import Link from 'next/link';

import { SearchFields } from '@/components/search-fields';
import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';

import { hasCriteria, type SearchParams } from '../_lib/params';

type SearchFormProps = {
    params: SearchParams;
    /** Places that have events or businesses now. Any other place can be typed too. */
    places: string[];
    placeError?: string;
    datesError?: string;
};

/** The search, filled in with what is in the address. It keeps the content type and goes back to page 1. */
export function SearchForm({ params, places, placeError, datesError }: SearchFormProps) {
    return (
        <Form action="/search" role="search" aria-label={EVENTS_AND_BRAND_SPACES_ENABLED ? 'Events, Brand Spaces, quizzes and people' : 'Quizzes and people'} className="list-filters search-form">
            <SearchFields
                values={params}
                placeListId="search-places"
                placeErrorId={placeError ? 'search-place-error' : undefined}
                datesErrorId={datesError ? 'search-dates-error' : undefined}
            />
            <datalist id="search-places">
                {places.map((place) => (
                    <option key={place} value={place} />
                ))}
            </datalist>
            {params.type ? <input type="hidden" name="type" value={params.type} /> : null}
            <button type="submit" className="btn">
                Search
            </button>
            {hasCriteria(params) ? (
                <Link href="/search" className="text-link">
                    Clear search
                </Link>
            ) : null}
            {placeError ? (
                <p id="search-place-error" role="alert" className="search-form__message search-form__message--error">
                    {placeError}
                </p>
            ) : null}
            {datesError ? (
                <p id="search-dates-error" role="alert" className="search-form__message search-form__message--error">
                    {datesError}
                </p>
            ) : null}
        </Form>
    );
}

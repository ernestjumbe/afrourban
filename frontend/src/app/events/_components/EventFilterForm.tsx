import Form from 'next/form';
import Link from 'next/link';

import { ONLINE, placeLabel, placeValue, type EventFilters } from '../_lib/filters';
import { CATEGORIES, type EventPlace } from '../_lib/schemas';

type EventFilterFormProps = {
    filters: EventFilters;
    /** Places that have events now, by country and then city. */
    places: EventPlace[];
};

/** Narrow the events by topic and place. The choice is kept in the address, so it can be shared. */
export function EventFilterForm({ filters, places }: EventFilterFormProps) {
    const countries = [...new Set(places.map(({ country }) => country))];
    const offered = [ONLINE, ...countries.map((country) => placeValue(country)), ...places.map(({ country, city }) => placeValue(country, city))];
    const isFiltered = Boolean(filters.topic || filters.place);

    return (
        <Form action="/events" aria-label="Filter events" className="list-filters">
            <label>
                <span>Topic</span>
                {/* The keys reset the fields when the filters in the address change. */}
                <select key={filters.topic} name="topic" defaultValue={filters.topic}>
                    <option value="">All topics</option>
                    {CATEGORIES.map(([value, label]) => (
                        <option key={value} value={value}>
                            {label}
                        </option>
                    ))}
                </select>
            </label>
            <label>
                <span>Place</span>
                <select key={filters.place} name="place" defaultValue={filters.place}>
                    <option value="">Everywhere</option>
                    <option value={ONLINE}>Online</option>
                    {/* An old link can name a place with nothing on now. */}
                    {filters.place && !offered.includes(filters.place) ? (
                        <option value={filters.place}>{placeLabel(filters.place)}</option>
                    ) : null}
                    {countries.map((country) => (
                        <optgroup key={country} label={country}>
                            <option value={placeValue(country)}>All of {country}</option>
                            {places
                                .filter((place) => place.country === country)
                                .map(({ city }) => (
                                    <option key={city} value={placeValue(country, city)}>
                                        {city}
                                    </option>
                                ))}
                        </optgroup>
                    ))}
                </select>
            </label>
            <button type="submit" className="btn btn-line">
                Show events
            </button>
            {isFiltered ? (
                <Link href="/events" className="text-link">
                    Clear filters
                </Link>
            ) : null}
        </Form>
    );
}

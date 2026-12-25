import type { Organization } from '@/app/account/organizations/_lib/schemas';
import type { EventItem } from '@/app/events/_lib/schemas';

import { isOnline } from './params';

/**
 * The country every town is in, when the search is for that country. The search
 * already says it, so rows can leave it out. Null when the search names a town,
 * because "London" alone does not say which one.
 */
function searchedCountry(place: string, towns: { name: string | null; country: string | null }[]): string | null {
    const [country, ...others] = new Set(towns.map((town) => town.country));
    // `Leeds, UK` names the country too.
    const typed = place.split(',').at(-1)!.trim().toLowerCase();

    if (!typed || isOnline(place) || !country || others.length > 0) {
        return null;
    }

    return towns.some((town) => town.name?.toLowerCase() === typed) ? null : country;
}

/** The events, without the country when the search is for it. */
export function eventsWithoutCountry(place: string, events: EventItem[]): EventItem[] {
    const towns = events.filter(({ location }) => location.type !== 'web').map(({ location }) => ({ name: location.city, country: location.country }));

    return searchedCountry(place, towns)
        ? events.map((event) => ({ ...event, location: { ...event.location, country: null } }))
        : events;
}

/** The businesses, without the country of their town when the search is for it. */
export function businessesWithoutCountry(place: string, businesses: Organization[]): Organization[] {
    return searchedCountry(place, businesses.flatMap((business) => business.place ?? []))
        ? businesses.map((business) => (business.place ? { ...business, place: { ...business.place, country: '' } } : business))
        : businesses;
}

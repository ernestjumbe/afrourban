import { DATE_CHOICES, PLACE_MAX_LENGTH, WORDS_MAX_LENGTH, type SearchParams } from '@/app/search/_lib/params';
import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';

type SearchFieldsProps = {
    values?: Pick<SearchParams, 'q' | 'place' | 'date' | 'from' | 'to'>;
    /** Id of the message about a field, when something is wrong with it. */
    placeErrorId?: string;
    datesErrorId?: string;
    /** Id of a `datalist` of places to suggest. */
    placeListId?: string;
};

/**
 * The fields of a search: words, place and when. Only words while events and Brand Spaces are off. Used by the search dialog and
 * the form on `/search`. The from and to dates only show for "Choose dates",
 * and the time zone only when a date is set;
 * that is done in CSS (`.search-form`), so it works before the page's code loads.
 */
export function SearchFields({ values, placeErrorId, datesErrorId, placeListId }: SearchFieldsProps) {
    const { q = '', place = '', date = '', from = '', to = '' } = values ?? {};

    return (
        <>
            {/* The keys reset the fields when the search in the address changes. */}
            <label>
                <span>Search for</span>
                <input key={q} name="q" type="search" defaultValue={q} maxLength={WORDS_MAX_LENGTH} placeholder={EVENTS_AND_BRAND_SPACES_ENABLED ? 'Jollof, barber, history' : 'Jollof, highlife, history'} />
            </label>
            {EVENTS_AND_BRAND_SPACES_ENABLED ? (
                <>
                    <label>
                        <span>Town, city or country</span>
                        <input
                            key={place}
                            name="place"
                            type="text"
                            defaultValue={place}
                            maxLength={PLACE_MAX_LENGTH}
                            autoComplete="off"
                            placeholder="Accra, or online"
                            list={placeListId}
                            aria-invalid={placeErrorId ? true : undefined}
                            aria-describedby={placeErrorId}
                        />
                    </label>
                    <label>
                        <span>When</span>
                        <select key={date} name="date" defaultValue={date}>
                            <option value="">Any time</option>
                            {DATE_CHOICES.map(({ value, label }) => (
                                <option key={value} value={value}>
                                    {label}
                                </option>
                            ))}
                        </select>
                    </label>
                    {/* From and to stay side by side. */}
                    <div className="search-form__dates">
                        {(
                            [
                                ['from', 'From', from],
                                ['to', 'To', to],
                            ] as const
                        ).map(([name, label, value]) => (
                            <label key={`${name} ${value}`} >
                                <span>{label}</span>
                                <input
                                    name={name}
                                    type="date"
                                    defaultValue={value}
                                    aria-invalid={datesErrorId && name === 'to' ? true : undefined}
                                    aria-describedby={name === 'to' ? datesErrorId : undefined}
                                />
                            </label>
                        ))}
                    </div>
                    <p className="search-form__message search-form__days">Days are local to each event.</p>
                </>
            ) : null}
        </>
    );
}

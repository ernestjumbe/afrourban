import Form from 'next/form';
import Link from 'next/link';

import { chosenTagName, DIFFICULTIES, hasFilters, LENGTHS, placeName, quizFiltersHref, QUIZZES_PATH, tagName, WORDS_MAX_LENGTH, type QuizFilters } from '../_lib/filters';
import { difficultyLabel, type QuizFilterOptions } from '../_lib/schemas';

type QuizFilterFormProps = {
    filters: QuizFilters;
    /** What published quizzes are about now, or null when that could not be loaded. */
    options: QuizFilterOptions | null;
};

type TagSelectProps = {
    name: 'topic' | 'period';
    label: string;
    /** The choice for no filter. */
    all: string;
    value: string;
    /** Undefined when they could not be loaded. The field is then left out, but keeps what was chosen. */
    choices: { slug: string; name: string }[] | undefined;
};

/** An old link can ask for something that no quiz has now. It stays chosen, to show why nothing is found. */
function NoQuizzesNow({ value, name, offered }: { value: string; name: string; offered: string[] }) {
    return value && !offered.includes(value) ? <option value={value}>{name} (no quizzes now)</option> : null;
}

function TagSelect({ name, label, all, value, choices }: TagSelectProps) {
    if (!choices) {
        return value ? <input type="hidden" name={name} value={value} /> : null;
    }

    return (
        <label>
            <span>{label}</span>
            {/* The keys reset the fields when the filters in the address change. */}
            <select key={value} name={name} defaultValue={value}>
                <option value="">{all}</option>
                <NoQuizzesNow value={value} name={tagName(value, choices)} offered={choices.map(({ slug }) => slug)} />
                {choices.map((choice) => (
                    <option key={choice.slug} value={choice.slug}>
                        {choice.name}
                    </option>
                ))}
            </select>
        </label>
    );
}

type Region = QuizFilterOptions['regions'][number];

/** The largest region around one, such as Africa for West Africa. */
function largestRegion(code: string | null, regions: Region[]): string | null {
    const region = regions.find((candidate) => candidate.code === code);

    return region?.parent ? largestRegion(region.parent, regions) : (region?.code ?? null);
}

/** One group for each large region: all of it, its smaller regions, then its countries. */
function PlaceSelect({ value, options }: { value: string; options: QuizFilterOptions | null }) {
    if (!options) {
        return value ? <input type="hidden" name="place" value={value} /> : null;
    }

    const { regions, countries } = options;
    const placeOption = ({ code, name }: { code: string; name: string }) => (
        <option key={code} value={code}>
            {name}
        </option>
    );

    return (
        <label>
            <span>Place</span>
            <select key={value} name="place" defaultValue={value}>
                <option value="">Everywhere</option>
                <NoQuizzesNow value={value} name={placeName(value, options)} offered={[...regions, ...countries].map(({ code }) => code)} />
                {regions
                    .filter(({ parent }) => !parent)
                    .map((group) => (
                        <optgroup key={group.code} label={group.name}>
                            <option value={group.code}>All of {group.name.replace(/^The /, 'the ')}</option>
                            {regions.filter(({ code, parent }) => parent && largestRegion(code, regions) === group.code).map(placeOption)}
                            {countries.filter(({ region }) => largestRegion(region, regions) === group.code).map(placeOption)}
                        </optgroup>
                    ))}
                {countries.filter(({ region }) => !largestRegion(region, regions)).map(placeOption)}
            </select>
        </label>
    );
}

/** Narrow the quizzes. The choice is kept in the address, so it can be shared, and it works without JavaScript. */
export function QuizFilterForm({ filters, options }: QuizFilterFormProps) {
    const tag = filters.tag ? chosenTagName(filters, options) : '';
    const more = [filters.length, filters.period, filters.new];

    return (
        <Form action={QUIZZES_PATH} role="search" aria-label="Filter quizzes" className="list-filters">
            <label>
                <span>Search for</span>
                <input key={filters.q} name="q" type="search" defaultValue={filters.q} maxLength={WORDS_MAX_LENGTH} placeholder="Jollof, highlife, history" />
            </label>
            <TagSelect name="topic" label="Topic" all="All topics" value={filters.topic} choices={options?.topics} />
            <PlaceSelect value={filters.place} options={options} />
            <label>
                <span>Difficulty</span>
                <select key={filters.difficulty} name="difficulty" defaultValue={filters.difficulty}>
                    <option value="">Any difficulty</option>
                    {DIFFICULTIES.map((value) => (
                        <option key={value} value={value}>
                            {difficultyLabel(value)}
                        </option>
                    ))}
                </select>
            </label>
            {/* Its fields are sent while it is closed too. */}
            <details key={more.join(' ')} open={more.some(Boolean)} className="list-filters__more">
                <summary>More filters</summary>
                <div className="list-filters__fields">
                    <label>
                        <span>Length</span>
                        <select name="length" defaultValue={filters.length}>
                            <option value="">Any length</option>
                            {LENGTHS.map(({ value, label }) => (
                                <option key={value} value={value}>
                                    {label}
                                </option>
                            ))}
                        </select>
                    </label>
                    <TagSelect name="period" label="Period" all="All periods" value={filters.period} choices={options?.periods} />
                    <label className="choice-line">
                        <input name="new" type="checkbox" value="1" defaultChecked={Boolean(filters.new)} />
                        <span>Not played yet</span>
                    </label>
                </div>
            </details>
            {tag ? (
                <p className="list-filters__tag">
                    <input type="hidden" name="tag" value={filters.tag} />
                    Tagged: {tag}{' '}
                    <Link href={quizFiltersHref({ ...filters, tag: '' })} aria-label={`Remove the tag ${tag}`} className="text-link">
                        Remove
                    </Link>
                </p>
            ) : null}
            <button type="submit" className="btn btn-line">
                Show quizzes
            </button>
            {hasFilters(filters) ? (
                <Link href={QUIZZES_PATH} className="text-link">
                    Clear filters
                </Link>
            ) : null}
        </Form>
    );
}

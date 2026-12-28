import Form from 'next/form';
import Link from 'next/link';

import { BUSINESS_KINDS } from '@/lib/topics';

type BusinessFilterFormProps = {
    search: string;
    /** A `BUSINESS_KINDS` value, or an empty string for every kind. */
    kind: string;
};

/** Find businesses by word, place or kind. The choice is kept in the address, so it can be shared. */
export function BusinessFilterForm({ search, kind }: BusinessFilterFormProps) {
    return (
        <Form action="/brand-spaces" role="search" aria-label="Brand Spaces" className="list-filters">
            <label>
                <span>Name, place or what they do</span>
                {/* The keys reset the fields when the filters in the address change. */}
                <input key={search} name="search" type="search" defaultValue={search} placeholder="Barber in Manchester" />
            </label>
            <label>
                <span>Kind</span>
                <select key={kind} name="kind" defaultValue={kind}>
                    <option value="">All kinds</option>
                    {BUSINESS_KINDS.map(({ value, name }) => (
                        <option key={value} value={value}>
                            {name}
                        </option>
                    ))}
                </select>
            </label>
            <button type="submit" className="btn btn-line">
                Search
            </button>
            {search || kind ? (
                <Link href="/brand-spaces" className="text-link">
                    Clear filters
                </Link>
            ) : null}
        </Form>
    );
}

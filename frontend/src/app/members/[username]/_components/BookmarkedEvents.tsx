import Link from 'next/link';

import { EventRows } from '@/app/events/_components/EventRows';
import { EventListSchema } from '@/app/events/_lib/schemas';
import { FormMessage } from '@/components/account/form-message';
import { djangoGet } from '@/lib/api/django-client';

const LISTS = [
    { when: 'upcoming', title: 'Coming up' },
    { when: 'past', title: 'Past' },
] as const;

const SHOWN = 5;

/**
 * The viewer's own bookmarks, for their own profile page only. Django answers
 * with the bookmarks of whoever asks, so this can never show someone else's.
 */
export async function BookmarkedEvents() {
    const lists = await Promise.all(
        LISTS.map(async (list) => ({
            ...list,
            result: await djangoGet(`/events/bookmarks/?when=${list.when}&page_size=${SHOWN}`, EventListSchema),
        })),
    );
    // Both lists mostly fail for the same reason, which is said once.
    const errors = new Set(lists.flatMap(({ result }) => (result.ok ? [] : [result.message])));
    const hasNone = lists.every(({ result }) => result.ok && result.data.count === 0);

    return (
        <section aria-label="Saved events" className="profile-part">
            <div>
                <h2 className="heading">Saved events</h2>
                <p className="reading">Only you see this.</p>
            </div>
            {[...errors].map((message) => (
                <FormMessage key={message} status="error" message={message} />
            ))}
            {hasNone ? (
                <p className="reading">
                    You have not bookmarked any events yet.{' '}
                    <Link href="/events" className="text-link">
                        Find an event
                    </Link>
                </p>
            ) : null}
            {lists.map(({ when, title, result }) =>
                result.ok && result.data.count > 0 ? (
                    <div key={when} className="profile-part__list">
                        <h3 className="heading-sm">{title}</h3>
                        <EventRows events={result.data.results} />
                        {result.data.count > result.data.results.length ? (
                            <Link href={`/account/events#${when}`} className="text-link text-link--tall justify-self-start">
                                See all {result.data.count}
                                <span className="sr-only"> in Saved events, {title}</span>
                            </Link>
                        ) : null}
                    </div>
                ) : null,
            )}
        </section>
    );
}

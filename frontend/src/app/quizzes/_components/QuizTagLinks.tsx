import Link from 'next/link';

import { quizFiltersHref } from '../_lib/filters';
import { quizPlaces, type Quiz } from '../_lib/schemas';

/** Links to the other quizzes about the same things. Nothing for a quiz without any, or from an older backend. */
export function QuizTagLinks({ quiz }: { quiz: Quiz }) {
    // Django sends tags by name. The position puts the periods in order of time.
    const tags = [...quiz.tags].sort((one, other) => (one.position ?? 0) - (other.position ?? 0));
    const tagged = (kind: string) => tags.flatMap((tag) => (tag.kind === kind && tag.slug ? { name: tag.name, slug: tag.slug } : []));
    const groups = [
        { label: 'Topics', links: tagged('topic').map(({ name, slug }) => ({ name, href: quizFiltersHref({ topic: slug }) })) },
        { label: 'Places', links: quizPlaces(quiz).map(({ name, code }) => ({ name, href: quizFiltersHref({ place: code }) })) },
        { label: 'Periods', links: tagged('period').map(({ name, slug }) => ({ name, href: quizFiltersHref({ period: slug }) })) },
        { label: 'Other tags', links: tagged('other').map(({ name, slug }) => ({ name, href: quizFiltersHref({ tag: slug }) })) },
    ].filter(({ links }) => links.length > 0);

    if (groups.length === 0) {
        return null;
    }

    return (
        <nav aria-labelledby="more-like-this" className="detail__section">
            <h2 id="more-like-this" className="heading">
                More like this
            </h2>
            {groups.map(({ label, links }) => (
                <ul key={label} aria-label={label} className="tag-links">
                    {links.map(({ name, href }) => (
                        <li key={href}>
                            <Link href={href}>{name}</Link>
                        </li>
                    ))}
                </ul>
            ))}
        </nav>
    );
}

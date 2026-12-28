import Link from 'next/link';

import { organizationAddress, organizationTypeLabel, type Organization } from '@/app/account/brand-spaces/_lib/schemas';
import { displayFontClass } from '@/lib/display-font';
import { groupByKind } from '@/lib/topics';

function businessFacts(business: Organization): string {
    const place = business.is_online_only ? 'online only' : organizationAddress(business).join(', ');

    return [organizationTypeLabel(business.organization_type), place].filter(Boolean).join(', ');
}

/** Businesses woven into one row for each kind, in the kind's topic colour. */
export function KindRows({ businesses }: { businesses: Organization[] }) {
    return (
        <div className="kind-rows bleed">
            {groupByKind(businesses).map(({ kind, items }) => (
                <section key={kind.name} aria-label={kind.name} className={`kind-row ${kind.topic}`}>
                    <div aria-hidden="true" className={`kind-row__band ${kind.pattern}`} />
                    <h2 className="kind-row__name">{kind.name}</h2>
                    <ul className="kind-row__items">
                        {items.map((business) => (
                            <li key={business.id} className="kind-row__item">
                                <div>
                                    <h3 className={`kind-row__title ${displayFontClass(business.name)}`}>
                                        <Link href={`/brand-spaces/${business.id}`} className="block-link">
                                            {business.name}
                                        </Link>
                                    </h3>
                                    <p className="kind-row__text">{business.description}</p>
                                </div>
                                <p className="kind-row__facts">{businessFacts(business)}</p>
                            </li>
                        ))}
                    </ul>
                </section>
            ))}
        </div>
    );
}

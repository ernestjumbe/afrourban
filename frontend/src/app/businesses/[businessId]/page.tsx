import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';

import { EventBlocks, EventRows } from '@/app/events/_components/EventRows';
import { EventListSchema } from '@/app/events/_lib/schemas';
import { FormMessage } from '@/components/account/form-message';
import { deriveInitials } from '@/components/account/identity-header';
import { ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { publicMediaUrl } from '@/lib/api/media';
import { displayFontClass } from '@/lib/display-font';
import { parseId } from '@/lib/parse-id';
import { businessKind } from '@/lib/topics';

import { OrganizationSchema, organizationTypeLabel } from '../../account/organizations/_lib/schemas';

export const metadata: Metadata = {
    title: 'Business',
    robots: { index: false },
};

const EVENTS_SHOWN = 20;

/** `/businesses/[businessId]`: who they are, what they host next and what they have hosted. */
export default async function BusinessPage({ params }: { params: Promise<{ businessId: string }> }) {
    const businessId = parseId((await params).businessId);

    if (!businessId) {
        notFound();
    }

    if (!(await readAccessToken())) {
        return <ListSignIn title="Business" body="Log in to see this business." path={`/businesses/${businessId}`} />;
    }

    const eventsPath = `/events/?organization_id=${businessId}&page_size=${EVENTS_SHOWN}`;
    const [result, upcoming, past] = await Promise.all([
        djangoGet(`/organizations/${businessId}/`, OrganizationSchema),
        djangoGet(eventsPath, EventListSchema),
        djangoGet(`${eventsPath}&when=past`, EventListSchema),
    ]);

    if (!result.ok) {
        if (result.status === 404) {
            notFound();
        }

        return <FormMessage status="error" message={result.message} />;
    }

    const business = result.data;
    const kind = businessKind(business.organization_type);
    const coverUrl = publicMediaUrl(business.cover_image_url);
    const logoUrl = publicMediaUrl(business.logo_url);

    return (
        <div className="detail">
            <Link href="/businesses" className="text-link detail__back">
                All businesses
            </Link>
            {coverUrl ? (
                // eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host
                <img src={coverUrl} alt="" className="detail__cover bleed" />
            ) : (
                <div aria-hidden="true" className={`detail__band bleed ${kind.topic} ${kind.pattern}`} />
            )}
            <section className="host">
                <div className="portrait host__picture">
                    {logoUrl ? (
                        // eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host
                        <img src={logoUrl} alt={`${business.name} logo`} />
                    ) : (
                        <span aria-hidden="true">{deriveInitials(business.name)}</span>
                    )}
                </div>
                <div className="host__name">
                    <h1 className={`title ${displayFontClass(business.name)}`}>{business.name}</h1>
                    <p className="reading detail__text">{business.description}</p>
                </div>
            </section>
            <dl className="facts facts--row">
                <div>
                    <dt>Kind of business</dt>
                    <dd>{organizationTypeLabel(business.organization_type)}</dd>
                </div>
                {business.is_online_only || business.physical_address ? (
                    <div>
                        <dt>Where</dt>
                        <dd>{business.is_online_only ? 'Online only' : business.physical_address}</dd>
                    </div>
                ) : null}
            </dl>
            <section className="detail__section">
                <h2 className="heading">Coming up</h2>
                {!upcoming.ok ? (
                    <FormMessage status="error" message={upcoming.message} />
                ) : upcoming.data.results.length > 0 ? (
                    <EventBlocks events={upcoming.data.results} />
                ) : (
                    <p className="reading">No events are coming up.</p>
                )}
                {upcoming.ok && upcoming.data.next ? <p className="reading">These are the next {EVENTS_SHOWN} of {upcoming.data.count}.</p> : null}
            </section>
            {past.ok && past.data.results.length > 0 ? (
                <section className="detail__section">
                    <h2 className="heading">Already hosted</h2>
                    <EventRows events={past.data.results} />
                    {past.data.next ? <p className="reading">These are the latest {EVENTS_SHOWN} of {past.data.count}.</p> : null}
                </section>
            ) : null}
        </div>
    );
}

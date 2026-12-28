import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import Link from 'next/link';
import { notFound } from 'next/navigation';

import { EventBlocks, EventRows } from '@/app/events/_components/EventRows';
import { EventListSchema, mapUrl } from '@/app/events/_lib/schemas';
import { auth } from '@/auth';
import { FormMessage } from '@/components/account/form-message';
import { deriveInitials } from '@/components/account/identity-header';
import { ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { publicMediaUrl } from '@/lib/api/media';
import { imageSources } from '@/lib/images/sources';
import { displayFontClass } from '@/lib/display-font';
import { parseId } from '@/lib/parse-id';
import { itemMetadata, pageMetadata } from '@/lib/share/metadata';
import { businessKind } from '@/lib/topics';

import { TownPrompt } from '../../account/organizations/_components/TownPrompt';
import {
    isOrganizationOwner,
    needsTown,
    organizationAddress,
    OrganizationSchema,
    organizationTypeLabel,
} from '../../account/organizations/_lib/schemas';
import { businessShare, getPublicBusiness } from '../_lib/share';

/** The tags name the business, from what anyone may see of it. */
export async function generateMetadata({ params }: { params: Promise<{ businessId: string }> }): Promise<Metadata> {
    const businessId = parseId((await params).businessId);
    const business = businessId ? await getPublicBusiness(businessId) : null;
    const extra = { robots: { index: false } };

    return business?.ok ? itemMetadata(businessShare(business.data), `/businesses/${businessId}`, extra) : pageMetadata('business', extra);
}

const EVENTS_SHOWN = 20;

/** The `(0)` in `+44 (0)20 …` is not dialled from abroad. */
function phoneLink(phone: string): string {
    return `tel:${phone.replace(/^(\+.*?)\(0\)/, '$1').replace(/(?!^\+)\D/g, '')}`;
}

type BusinessHeaderProps = {
    business: { name: string; description: string; organization_type: string };
    coverUrl?: string | null;
    coverSmallUrl?: string | null;
    logoUrl?: string | null;
    /** The main button, and any beside it. */
    children?: ReactNode;
    /** Below the buttons. */
    note?: ReactNode;
};

/** The business's cover or pattern, picture, name and description. */
function BusinessHeader({ business, coverUrl, coverSmallUrl, logoUrl, children, note }: BusinessHeaderProps) {
    const kind = businessKind(business.organization_type);

    return (
        <>
            <Link href="/businesses" className="text-link detail__back">
                All businesses
            </Link>
            {coverUrl ? (
                // eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host
                <img {...imageSources('cover', coverUrl, coverSmallUrl, '(min-width: 1440px) 1440px, 100vw')} alt="" className="detail__cover bleed" />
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
                    {children ? <div className="empty-page__actions">{children}</div> : null}
                    {note}
                </div>
            </section>
        </>
    );
}

/** For visitors who are not signed in: which business this is. How to reach it needs an account. */
async function SignedOutBusiness({ businessId }: { businessId: number }) {
    const path = `/businesses/${businessId}`;
    const result = await getPublicBusiness(businessId);

    if (!result.ok) {
        if (result.status === 404) {
            notFound();
        }

        return <ListSignIn title="Business" body="Log in to see this business." path={path} />;
    }

    const business = result.data;

    return (
        <div className="detail">
            <BusinessHeader business={business}>
                <Link href={`/login?callbackUrl=${encodeURIComponent(path)}`} className="btn">
                    Log in to see more
                </Link>
            </BusinessHeader>
            <dl className="facts facts--row">
                <div>
                    <dt>Kind of business</dt>
                    <dd>{organizationTypeLabel(business.organization_type)}</dd>
                </div>
            </dl>
            <section className="detail__section">
                <h2 className="heading">Want to know more?</h2>
                <p className="reading">
                    Log in to see where to find them, how to contact them and what they host. You need an account for that.
                </p>
                <Link href="/registration" className="btn btn-line">
                    Create an account
                </Link>
            </section>
        </div>
    );
}

/** `/businesses/[businessId]`: who they are, what they host next and what they have hosted. */
export default async function BusinessPage({ params }: { params: Promise<{ businessId: string }> }) {
    const businessId = parseId((await params).businessId);

    if (!businessId) {
        notFound();
    }

    if (!(await readAccessToken())) {
        return SignedOutBusiness({ businessId });
    }

    const eventsPath = `/events/?organization_id=${businessId}&page_size=${EVENTS_SHOWN}`;
    const [session, result, upcoming, past] = await Promise.all([
        auth(),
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
    const address = organizationAddress(business);

    return (
        <div className="detail">
            <BusinessHeader
                business={business}
                coverUrl={publicMediaUrl(business.cover_image_url)}
                coverSmallUrl={publicMediaUrl(business.cover_image_small_url)}
                logoUrl={publicMediaUrl(business.logo_url)}
                note={needsTown(business, session?.user?.id) ? <TownPrompt organization={business} /> : null}
            >
                {business.website_url ? (
                    <a href={business.website_url} rel="noopener noreferrer nofollow" className="btn">
                        Visit website
                    </a>
                ) : null}
                {isOrganizationOwner(business, session?.user?.id) ? (
                    <Link href={`/account/organizations/${business.id}/edit`} className="btn btn-line">
                        Edit this business
                    </Link>
                ) : null}
            </BusinessHeader>
            <dl className="facts facts--row">
                <div>
                    <dt>Kind of business</dt>
                    <dd>{organizationTypeLabel(business.organization_type)}</dd>
                </div>
                {business.is_online_only ? (
                    <div>
                        <dt>Where</dt>
                        <dd>Online only</dd>
                    </div>
                ) : address.length > 0 ? (
                    <div>
                        <dt>Where</dt>
                        <dd>
                            {address.map((line, index) => (
                                <span key={index} className="facts__line">
                                    {line}
                                </span>
                            ))}
                            <a href={mapUrl(address, business)} rel="noopener noreferrer" className="text-link facts__link">
                                Open in Google Maps
                            </a>
                        </dd>
                    </div>
                ) : null}
                {business.contact_email || business.contact_phone ? (
                    <div>
                        <dt>Contact</dt>
                        <dd>
                            {business.contact_phone ? (
                                <span className="facts__line">
                                    <a href={phoneLink(business.contact_phone)} className="text-link">
                                        {business.contact_phone}
                                    </a>
                                </span>
                            ) : null}
                            {business.contact_email ? (
                                <span className="facts__line">
                                    <a href={`mailto:${business.contact_email}`} className="text-link">
                                        {business.contact_email}
                                    </a>
                                </span>
                            ) : null}
                        </dd>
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

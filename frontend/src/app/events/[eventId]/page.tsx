import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import Link from 'next/link';
import { notFound } from 'next/navigation';

import { FormMessage } from '@/components/account/form-message';
import { ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { publicMediaUrl } from '@/lib/api/media';
import { imageSources } from '@/lib/images/sources';
import { displayFontClass } from '@/lib/display-font';
import { parseId } from '@/lib/parse-id';
import { itemMetadata, pageMetadata } from '@/lib/share/metadata';
import { eventTopic } from '@/lib/topics';

import { BookmarkButton } from '../_components/BookmarkButton';
import { EventRows } from '../_components/EventRows';
import { formatEventHeadline, formatEventTime } from '../_lib/format';
import { categoryLabel, eventAddress, EventListSchema, eventPlace, EventSchema, eventTimes, mapUrl } from '../_lib/schemas';
import { eventShare, eventSummaryHeadline, eventSummaryPlace, getPublicEvent } from '../_lib/share';

/** The tags name the event, from what anyone may see of it. */
export async function generateMetadata({ params }: { params: Promise<{ eventId: string }> }): Promise<Metadata> {
    const eventId = parseId((await params).eventId);
    const event = eventId ? await getPublicEvent(eventId) : null;
    const extra = { robots: { index: false } };

    return event?.ok ? itemMetadata(eventShare(event.data), `/events/${eventId}`, extra) : pageMetadata('event', extra);
}

const PAST_SHOWN = 3;

type EventHeroProps = {
    event: { title: string; category: string; end_at: string };
    when: string;
    place: string;
    coverUrl?: string | null;
    coverSmallUrl?: string | null;
    /** The main button. */
    children?: ReactNode;
};

/** The event's name, day and place on its topic colour. */
function EventHero({ event, when, place, coverUrl, coverSmallUrl, children }: EventHeroProps) {
    return (
        <section className={`detail-hero bleed ${eventTopic(event.category)}`}>
            <div aria-hidden="true" className="detail-hero__edge pattern-bars" />
            <div className="detail-hero__body">
                <h1 className={`title ${displayFontClass(event.title)}`}>{event.title}</h1>
                <div>
                    <div className="detail-hero__facts">
                        <p>{when}</p>
                        {place ? <p>{place}</p> : null}
                        {new Date(event.end_at) <= new Date() ? <p>This event has ended.</p> : null}
                    </div>
                    {children}
                </div>
            </div>
            {coverUrl ? (
                // eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host
                <img
                    {...imageSources('cover', coverUrl, coverSmallUrl, '(min-width: 1440px) 640px, (min-width: 768px) 44vw, 100vw')}
                    alt=""
                    className="detail-hero__image"
                />
            ) : null}
        </section>
    );
}

/** For visitors who are not signed in: which event this is. The host, address and links need an account. */
async function SignedOutEvent({ eventId }: { eventId: number }) {
    const path = `/events/${eventId}`;
    const result = await getPublicEvent(eventId);

    if (!result.ok) {
        if (result.status === 404) {
            notFound();
        }

        return <ListSignIn title="Event" body="Log in to see this event." path={path} />;
    }

    const event = result.data;
    const isOnline = event.location_type === 'web';

    return (
        <div className="detail">
            <Link href="/events" className="text-link detail__back">
                All events
            </Link>
            <EventHero event={event} when={eventSummaryHeadline(event)} place={eventSummaryPlace(event)}>
                <Link href={`/login?callbackUrl=${encodeURIComponent(path)}`} className="btn btn-on-topic">
                    Log in to see more
                </Link>
            </EventHero>
            <section className="detail__section">
                <h2 className="heading">Want to know more?</h2>
                <p className="reading">
                    Log in to see what it is about, who hosts it and {isOnline ? 'how to join' : 'where exactly it is'}. You need an account
                    for that.
                </p>
                <Link href="/registration" className="btn btn-line">
                    Create an account
                </Link>
            </section>
        </div>
    );
}

/** `/events/[eventId]`: one event, how to go, and who hosts it. */
export default async function EventPage({ params }: { params: Promise<{ eventId: string }> }) {
    const eventId = parseId((await params).eventId);

    if (!eventId) {
        notFound();
    }

    if (!(await readAccessToken())) {
        return SignedOutEvent({ eventId });
    }

    const result = await djangoGet(`/events/${eventId}/`, EventSchema);

    if (!result.ok) {
        if (result.status === 404) {
            notFound();
        }

        return <FormMessage status="error" message={result.message} />;
    }

    const event = result.data;
    const { location } = event;
    const hostId = event.organization_id;
    // One more than we show, in case this event is itself one of them.
    const past = hostId
        ? await djangoGet(`/events/?organization_id=${hostId}&when=past&page_size=${PAST_SHOWN + 1}`, EventListSchema)
        : null;
    const pastEvents = past?.ok ? past.data.results.filter((item) => item.id !== event.id).slice(0, PAST_SHOWN) : [];
    const hasEnded = new Date(event.end_at) <= new Date();
    const joinUrl = location.type === 'web' ? location.web_url : null;
    const address = location.type === 'web' ? [] : eventAddress(event);
    const coverUrl = publicMediaUrl(event.cover_image_url);

    return (
        <div className="detail">
            <Link href="/events" className="text-link detail__back">
                All events
            </Link>
            <EventHero
                event={event}
                when={formatEventHeadline(eventTimes(event))}
                place={[location.venue, eventPlace(event)].filter(Boolean).join(', ')}
                coverUrl={coverUrl}
                coverSmallUrl={publicMediaUrl(event.cover_image_small_url)}
            >
                <div className="empty-page__actions">
                    {!hasEnded && event.tickets_url ? (
                        <a href={event.tickets_url} rel="noopener noreferrer nofollow" className="btn btn-on-topic">
                            Get tickets
                        </a>
                    ) : null}
                    {!hasEnded && joinUrl ? (
                        <a href={joinUrl} rel="noopener noreferrer nofollow" className="btn btn-on-topic">
                            Join online
                        </a>
                    ) : null}
                    <BookmarkButton
                        event={{ id: event.id, title: event.title, isBookmarked: event.is_bookmarked }}
                        refreshes
                        className="btn btn-on-topic-line"
                    />
                    {event.is_mine ? (
                        <Link href={`/account/hosting/${event.id}/edit`} className="btn btn-on-topic-line">
                            Edit event
                        </Link>
                    ) : null}
                </div>
            </EventHero>
            <div className="detail__columns">
                <section className="detail__section">
                    <h2 className="heading">About this event</h2>
                    <p className="reading detail__text">{event.description}</p>
                </section>
                <dl className="facts">
                    <div>
                        <dt>When</dt>
                        <dd>{formatEventTime(eventTimes(event))}</dd>
                    </div>
                    <div>
                        <dt>Where</dt>
                        {address.length > 0 ? (
                            <dd>
                                {address.map((line) => (
                                    <span key={line} className="facts__line">
                                        {line}
                                    </span>
                                ))}
                                {location.street ? null : (
                                    <span className="facts__note">The host has not given a street address.</span>
                                )}
                                <a href={mapUrl(address, location)} rel="noopener noreferrer" className="text-link facts__link">
                                    Open in Google Maps
                                </a>
                            </dd>
                        ) : (
                            <dd>Online</dd>
                        )}
                    </div>
                    <div>
                        <dt>Kind of event</dt>
                        <dd>{categoryLabel(event.category)}</dd>
                    </div>
                </dl>
            </div>
            {hostId && event.organization_name ? (
                <section className="panel detail__columns">
                    <div className="detail__section">
                        <p className="detail__label">Hosted by</p>
                        <h2 className={`heading ${displayFontClass(event.organization_name)}`}>{event.organization_name}</h2>
                        <Link href={`/brand-spaces/${hostId}`} className="btn btn-line">
                            See more from this host
                        </Link>
                    </div>
                    {pastEvents.length > 0 ? (
                        <div className="detail__section">
                            <h3 className="heading-sm">They have already hosted</h3>
                            <EventRows events={pastEvents} />
                        </div>
                    ) : null}
                </section>
            ) : null}
        </div>
    );
}

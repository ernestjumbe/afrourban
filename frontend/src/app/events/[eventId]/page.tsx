import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';

import { FormMessage } from '@/components/account/form-message';
import { ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { publicMediaUrl } from '@/lib/api/media';
import { displayFontClass } from '@/lib/display-font';
import { parseId } from '@/lib/parse-id';
import { eventTopic } from '@/lib/topics';

import { EventRows } from '../_components/EventRows';
import { formatEventTime } from '../_lib/format';
import { categoryLabel, EventListSchema, eventPlace, EventSchema } from '../_lib/schemas';

export const metadata: Metadata = {
    title: 'Event',
    robots: { index: false },
};

const PAST_SHOWN = 3;

/** `/events/[eventId]`: one event, how to go, and who hosts it. */
export default async function EventPage({ params }: { params: Promise<{ eventId: string }> }) {
    const eventId = parseId((await params).eventId);

    if (!eventId) {
        notFound();
    }

    if (!(await readAccessToken())) {
        return <ListSignIn title="Event" body="Log in to see this event." path={`/events/${eventId}`} />;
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
    const when = formatEventTime(event.start_at, event.end_at);
    const where =
        location.type === 'web' ? 'Online' : [location.city, location.state, location.postcode, location.country].filter(Boolean).join(', ');
    const coverUrl = publicMediaUrl(event.cover_image_url);

    return (
        <div className="detail">
            <Link href="/events" className="text-link detail__back">
                All events
            </Link>
            <section className={`detail-hero bleed ${eventTopic(event.category)}`}>
                <div aria-hidden="true" className="detail-hero__edge pattern-bars" />
                <div className="detail-hero__body">
                    <h1 className={`title ${displayFontClass(event.title)}`}>{event.title}</h1>
                    <div>
                        <p className="detail-hero__facts">{[when, eventPlace(event)].filter(Boolean).join(', ')}</p>
                        {hasEnded ? (
                            <p className="detail-hero__facts">This event has ended.</p>
                        ) : event.tickets_url || joinUrl ? (
                            <div className="empty-page__actions">
                                {event.tickets_url ? (
                                    <a href={event.tickets_url} rel="noopener noreferrer nofollow" className="btn btn-on-topic">
                                        Get tickets
                                    </a>
                                ) : null}
                                {joinUrl ? (
                                    <a href={joinUrl} rel="noopener noreferrer nofollow" className="btn btn-on-topic">
                                        Join online
                                    </a>
                                ) : null}
                            </div>
                        ) : null}
                    </div>
                </div>
                {coverUrl ? (
                    // eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host
                    <img src={coverUrl} alt="" className="detail-hero__image" />
                ) : null}
            </section>
            <div className="detail__columns">
                <section className="detail__section">
                    <h2 className="heading">About this event</h2>
                    <p className="reading detail__text">{event.description}</p>
                </section>
                <dl className="facts">
                    <div>
                        <dt>When</dt>
                        <dd>{when}</dd>
                    </div>
                    {where ? (
                        <div>
                            <dt>Where</dt>
                            <dd>{where}</dd>
                        </div>
                    ) : null}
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
                        <Link href={`/businesses/${hostId}`} className="btn btn-line">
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

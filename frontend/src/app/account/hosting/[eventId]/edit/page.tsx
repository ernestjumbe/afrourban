import Link from 'next/link';
import { notFound } from 'next/navigation';

import { EventSchema } from '@/app/events/_lib/schemas';
import { AccountSection, FormMessage, ImageUploadField } from '@/components/account';
import { searchAddresses, searchPlaces } from '@/components/address/actions';
import { djangoGet } from '@/lib/api/django-client';
import { publicMediaUrl } from '@/lib/api/media';
import { displayFontClass } from '@/lib/display-font';
import { IMAGE_ACCEPT, MAX_IMAGE_BYTES } from '@/lib/forms/image-file';
import { parseId } from '@/lib/parse-id';
import { pageMetadata } from '@/lib/share/metadata';

import { EventForm } from '../../_components/EventForm';
import { loadPreviousAddresses } from '../../_lib/load';
import { eventFormValues } from '../../_lib/schemas';
import { timeZones } from '../../_lib/time-zones';
import { removeCover, updateEvent, uploadCover } from '../../actions';

export const metadata = pageMetadata('edit-event');

type EditEventPageProps = {
    params: Promise<{ eventId: string }>;
    searchParams: Promise<{ created?: string | string[] }>;
};

/**
 * `/account/hosting/[eventId]/edit`: the cover image and every field but the
 * host. Anyone who does not host the event, staff too, gets `notFound()` (FR-19).
 */
export default async function EditEventPage({ params, searchParams }: EditEventPageProps) {
    const eventId = parseId((await params).eventId);

    if (eventId === null) {
        notFound();
    }

    const [result, previousAddresses, query] = await Promise.all([
        djangoGet(`/events/${eventId}/`, EventSchema),
        loadPreviousAddresses(),
        searchParams,
    ]);

    if (!result.ok) {
        if (result.status === 404) {
            notFound();
        }

        return <FormMessage status="error" message={result.message} />;
    }

    const event = result.data;

    if (!event.is_mine) {
        notFound();
    }

    return (
        <div className="flex flex-col gap-8">
            <Link href="/account/hosting" className="text-link self-start">
                All your events
            </Link>
            <div className="flex flex-col gap-3">
                <h2 className={`heading ${displayFontClass(event.title)}`}>{event.title}</h2>
                <Link href={`/events/${event.id}`} className="text-link self-start">
                    See the event page
                </Link>
            </div>

            {query.created === '1' ? <FormMessage status="success" message="Event created. You can add a cover image now." /> : null}

            <AccountSection title="Cover image" description="A wide image works best.">
                <ImageUploadField
                    label="Cover image"
                    hidesLabel
                    name="cover_image"
                    shape="banner"
                    currentUrl={publicMediaUrl(event.cover_image_url)}
                    uploadAction={uploadCover.bind(null, event.id)}
                    removeAction={removeCover.bind(null, event.id)}
                    accept={IMAGE_ACCEPT}
                    maxBytes={MAX_IMAGE_BYTES}
                />
            </AccountSection>

            <AccountSection
                title="Details"
                description="When you change the time, place or title, we tell the people who bookmarked the event."
            >
                <EventForm
                    mode="edit"
                    action={updateEvent.bind(null, event.id)}
                    hostName={event.organization_name ?? 'Yourself'}
                    previousAddresses={previousAddresses}
                    searchPlaces={searchPlaces}
                    searchAddresses={searchAddresses}
                    timeZones={timeZones()}
                    initialValues={eventFormValues(event)}
                />
            </AccountSection>
        </div>
    );
}

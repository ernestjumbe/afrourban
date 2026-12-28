import Link from 'next/link';

import { AccountSection, FormMessage } from '@/components/account';
import { searchAddresses, searchPlaces } from '@/components/address/actions';
import { pageMetadata } from '@/lib/share/metadata';

import { EventForm } from '../_components/EventForm';
import { loadBusinesses, loadPreviousAddresses } from '../_lib/load';
import { eventFormValues } from '../_lib/schemas';
import { timeZones } from '../_lib/time-zones';
import { createEvent } from '../actions';

export const metadata = pageMetadata('new-event');

/** `/account/hosting/new`: creates the event, then opens its edit page for a cover image (FR-18). */
export default async function NewEventPage() {
    const [businesses, previousAddresses] = await Promise.all([loadBusinesses(), loadPreviousAddresses()]);

    return (
        <div className="flex flex-col gap-6">
            <Link href="/account/hosting" className="text-link self-start">
                All your events
            </Link>
            <AccountSection title="Create an event" description="You can add a cover image once it is created.">
                <div className="grid gap-6">
                    {/* The host cannot be changed later, so nobody should find out afterwards. */}
                    {businesses === null ? (
                        <FormMessage
                            status="error"
                            message="Your Brand Spaces could not be loaded, so this event can only be your own. To host for a Brand Space, try again later."
                        />
                    ) : null}
                    <EventForm
                        mode="create"
                        action={createEvent}
                        businesses={businesses ?? []}
                        previousAddresses={previousAddresses}
                        searchPlaces={searchPlaces}
                        searchAddresses={searchAddresses}
                        timeZones={timeZones()}
                        initialValues={eventFormValues()}
                    />
                </div>
            </AccountSection>
        </div>
    );
}

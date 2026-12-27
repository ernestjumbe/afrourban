import { AccountSection, FormMessage } from '@/components/account';
import { PageLinks } from '@/components/list-page';
import { PeopleSection } from '@/components/members/PeopleSection';
import { djangoGet } from '@/lib/api/django-client';
import { MemberListSchema, PrivacySchema } from '@/lib/members/schemas';
import { parsePage } from '@/lib/pagination';
import { pageMetadata } from '@/lib/share/metadata';

import { NoProfile } from '../_components/NoProfile';
import { ProfileSchema } from '../profile/_lib/schemas';
import { PrivacyForm } from './_components/PrivacyForm';

export const metadata = pageMetadata('account-privacy');

/** `/account/privacy`: who sees the profile, which parts, and the people who are blocked. */
export default async function AccountPrivacyPage({ searchParams }: { searchParams: Promise<{ blocked?: string | string[] }> }) {
    const page = parsePage((await searchParams).blocked);
    const [privacy, blocked] = await Promise.all([
        djangoGet('/members/me/privacy/', PrivacySchema),
        djangoGet(`/members/me/blocked/?page=${page}`, MemberListSchema),
    ]);

    if (!privacy.ok) {
        return <NoProfile title="Privacy" failure={privacy} />;
    }

    // Only then does the page have to say which of the two reasons it is.
    const profile = privacy.data.is_locked ? await djangoGet('/profiles/me/', ProfileSchema) : null;

    return (
        <div className="flex flex-col gap-8">
            <AccountSection title="Privacy" description="Who can follow you, and what they see on your profile.">
                <PrivacyForm privacy={privacy.data} hasDateOfBirth={!profile?.ok || profile.data.date_of_birth !== null} />
            </AccountSection>
            {blocked.ok ? (
                <PeopleSection
                    kind="blocked"
                    title="Blocked people"
                    description="You cannot find or open each other’s profiles. Unblocking does not bring a follow back."
                    empty={blocked.data.count > 0 ? 'There is nobody on this page of the list.' : 'You have not blocked anyone.'}
                    members={blocked.data.results}
                >
                    <PageLinks path="/account/privacy" page={page} param="blocked" label="Blocked people" result={blocked.data} />
                </PeopleSection>
            ) : (
                <FormMessage status="error" message={blocked.message} />
            )}
        </div>
    );
}

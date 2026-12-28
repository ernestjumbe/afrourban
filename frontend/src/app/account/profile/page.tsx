import Link from 'next/link';

import { AccountSection, FormMessage, IdentityHeader, ImageUploadField } from '@/components/account';
import { djangoGet } from '@/lib/api/django-client';
import { IMAGE_ACCEPT, MAX_IMAGE_BYTES } from '@/lib/forms/image-file';

import { removeAvatar, uploadAvatar } from './actions';
import { ProfileForm } from './_components/ProfileForm';
import { ProfileSchema, type Profile } from './_lib/schemas';
import { publicMediaUrl } from '@/lib/api/media';
import { latestDateOfBirth, MINIMUM_AGE, toIsoDate } from '@/lib/date-of-birth';
import { memberPath } from '@/lib/members/paths';
import { PrivacySchema } from '@/lib/members/schemas';
import { pageMetadata } from '@/lib/share/metadata';

export const metadata = pageMetadata('profile');

/**
 * Person profile editor — `/account/profile`
 *
 * Server component: loads `GET /profiles/me/` through the BFF client, then
 * renders the identity header, read-only account details, the
 * avatar control and the profile form. The account layout guarantees a session.
 */
export default async function ProfilePage() {
    const [result, privacy] = await Promise.all([
        djangoGet('/profiles/me/', ProfileSchema),
        // Says the member's current username. Staff have no profile page and get an error.
        djangoGet('/members/me/privacy/', PrivacySchema),
    ]);

    if (!result.ok) {
        if (result.status === 404) {
            return (
                <AccountSection
                    title="Your profile isn't set up yet"
                    description="We couldn't find a profile for your account. Profiles are created when you register; please contact support if this persists."
                >
                    <p className="reading">
                        Your account settings and businesses are still available from the menu above.
                    </p>
                </AccountSection>
            );
        }

        return (
            <AccountSection title="Profile">
                <FormMessage status="error" message={`We couldn't load your profile. ${result.message}`} />
            </AccountSection>
        );
    }

    const profile = result.data;
    const displayName = profile.display_name.trim();

    return (
        <div className="flex flex-col gap-10">
            <IdentityHeader
                title={displayName || 'Your profile'}
                caption="Member profile"
                imageUrl={publicMediaUrl(profile.avatar)}
                imageShape="circle"
                initials={displayName ? undefined : initialsFromEmail(profile.email)}
            >
                {privacy.ok ? (
                    <Link href={memberPath(privacy.data.username)} className="btn btn-line">
                        See your profile
                    </Link>
                ) : null}
            </IdentityHeader>

            <AccountSection title="Account details" description="These details come from your account and can't be edited here.">
                <ProfileDetails profile={profile} />
            </AccountSection>

            <AccountSection title="Avatar" description="A square photo works best. It is shown in a circle.">
                <ImageUploadField
                    label="Avatar"
                    hidesLabel
                    name="avatar"
                    currentUrl={publicMediaUrl(profile.avatar)}
                    shape="circle"
                    accept={IMAGE_ACCEPT}
                    maxBytes={MAX_IMAGE_BYTES}
                    uploadAction={uploadAvatar}
                    removeAction={removeAvatar}
                />
            </AccountSection>

            <AccountSection title="About you" description="How you appear to the AfroUrban community.">
                <ProfileForm
                    maxDateOfBirth={latestDateOfBirth(MINIMUM_AGE, toIsoDate(new Date()))}
                    dateOfBirth={profile.date_of_birth}
                    initialValues={{
                        display_name: profile.display_name,
                        bio: profile.bio,
                        phone_number: profile.phone_number,
                        date_of_birth: '',
                    }}
                />
            </AccountSection>
        </div>
    );
}

function initialsFromEmail(email: string | null | undefined): string | undefined {
    const first = email?.trim()[0];

    return first ? first.toUpperCase() : undefined;
}

function ProfileDetails({ profile }: { profile: Profile }) {
    const details = [
        { term: 'Email', value: profile.email || 'Not available' },
        { term: 'Age', value: profile.age === null ? 'Not provided' : String(profile.age) },
    ];

    return (
        <dl className="m-0 grid gap-5 sm:grid-cols-2">
            {details.map(({ term, value }) => (
                <div key={term} className="min-w-0">
                    <dt className="fact-term">{term}</dt>
                    <dd className="fact-value">{value}</dd>
                </div>
            ))}
        </dl>
    );
}

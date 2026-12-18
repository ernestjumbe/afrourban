import type { Metadata } from 'next';

import { AccountSection, FormMessage, IdentityHeader, ImageUploadField } from '@/components/account';
import { djangoGet } from '@/lib/api/django-client';
import { IMAGE_ACCEPT, MAX_IMAGE_BYTES } from '@/lib/forms/image-file';

import { removeAvatar, uploadAvatar } from './actions';
import { ProfileForm } from './_components/ProfileForm';
import { ageStatusLabel, ProfileSchema, toIsoDate, type Profile } from './_lib/schemas';
import { publicMediaUrl } from '@/lib/api/media';

export const metadata: Metadata = {
    title: 'Profile',
};

/**
 * Person profile editor — `/account/profile`
 *
 * Server component: loads `GET /profiles/me/` through the BFF client, then
 * renders the identity header (RECIPES §5), read-only account details, the
 * avatar control and the profile form. The account layout guarantees a session.
 */
export default async function ProfilePage() {
    const result = await djangoGet('/profiles/me/', ProfileSchema);

    if (!result.ok) {
        if (result.status === 404) {
            return (
                <AccountSection
                    title="Your profile isn't set up yet"
                    description="We couldn't find a profile for your account. Profiles are created when you register; please contact support if this persists."
                >
                    <p className="m-0 text-[14px] leading-6 text-white/60">
                        Your account settings and organizations are still available from the menu above.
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
                eyebrow="Member profile"
                imageUrl={publicMediaUrl(profile.avatar)}
                imageShape="circle"
                initials={displayName ? undefined : initialsFromEmail(profile.email)}
            />

            <AccountSection title="Account details" description="These details come from your account and can't be edited here.">
                <ProfileDetails profile={profile} />
            </AccountSection>

            <AccountSection title="Avatar" description="A square photo works best. It is shown in a circle.">
                <ImageUploadField
                    label="Avatar"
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
                    maxDateOfBirth={toIsoDate(new Date())}
                    initialValues={{
                        display_name: profile.display_name,
                        bio: profile.bio,
                        phone_number: profile.phone_number,
                        date_of_birth: profile.date_of_birth ?? '',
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
        { term: 'Age status', value: ageStatusLabel(profile.age_verification_status) },
    ];

    return (
        <dl className="m-0 grid gap-5 sm:grid-cols-3">
            {details.map(({ term, value }) => (
                <div key={term} className="min-w-0">
                    <dt className="text-[11px] font-bold uppercase tracking-[1.5px] text-white/45">{term}</dt>
                    <dd className="m-0 mt-1.5 break-words text-[15px] text-white">{value}</dd>
                </div>
            ))}
        </dl>
    );
}

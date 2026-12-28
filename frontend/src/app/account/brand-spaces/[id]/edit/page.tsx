import Link from 'next/link';
import { notFound } from 'next/navigation';

import { auth } from '@/auth';
import { AccountSection, FormMessage, IdentityHeader } from '@/components/account';
import { searchAddresses, searchPlaces } from '@/components/address/actions';
import { djangoGet } from '@/lib/api/django-client';

import { OrganizationForm } from '../../_components/OrganizationForm';
import { OrganizationImages } from '../../_components/OrganizationImages';
import {
    isOrganizationOwner,
    organizationFormValues,
    OrganizationSchema,
    organizationTypeLabel,
    parseOrganizationId,
} from '../../_lib/schemas';
import { removeCover, removeLogo, updateOrganization, uploadCover, uploadLogo } from '../../actions';
import { publicMediaUrl } from '@/lib/api/media';
import { pageMetadata } from '@/lib/share/metadata';

export const metadata = pageMetadata('edit-brand-space');

type EditOrganizationPageProps = {
    params: Promise<{ id: string }>;
    searchParams: Promise<{ created?: string | string[] }>;
};

/**
 * Edit organization — `/account/brand-spaces/[id]/edit`
 *
 * Server Component: identity header, then images and details.
 * Owners only: anyone else — staff included — gets `notFound()` (FR-18).
 */
export default async function EditOrganizationPage({ params, searchParams }: EditOrganizationPageProps) {
    const id = parseOrganizationId((await params).id);

    if (id === null) {
        notFound();
    }

    const [session, result, query] = await Promise.all([
        auth(),
        djangoGet(`/organizations/${id}/`, OrganizationSchema),
        searchParams,
    ]);

    if (!result.ok) {
        if (result.status === 404 || result.status === 403) {
            notFound();
        }

        return <FormMessage status="error" message={result.message} />;
    }

    const organization = result.data;

    if (!isOrganizationOwner(organization, session?.user?.id)) {
        notFound();
    }

    const justCreated = query.created === '1';

    return (
        <div className="flex flex-col gap-8">
            <Link
                href="/account/brand-spaces"
                className="text-link self-start"
            >
                All your Brand Spaces
            </Link>

            <IdentityHeader
                title={organization.name}
                caption={organizationTypeLabel(organization.organization_type)}
                coverUrl={publicMediaUrl(organization.cover_image_url)}
                coverSmallUrl={publicMediaUrl(organization.cover_image_small_url)}
                imageUrl={publicMediaUrl(organization.logo_url)}
                imageShape="square"
            />

            {justCreated ? <FormMessage status="success" message="Brand Space added. You can add a logo and cover image now." /> : null}

            <AccountSection title="Images" description="A square logo and a wide cover image.">
                <OrganizationImages
                    logo={{
                        url: publicMediaUrl(organization.logo_url),
                        upload: uploadLogo.bind(null, organization.id),
                        remove: removeLogo.bind(null, organization.id),
                    }}
                    cover={{
                        url: publicMediaUrl(organization.cover_image_url),
                        upload: uploadCover.bind(null, organization.id),
                        remove: removeCover.bind(null, organization.id),
                    }}
                />
            </AccountSection>

            <AccountSection title="Details" description="How your Brand Space appears in the directory.">
                <OrganizationForm
                    mode="edit"
                    searchPlaces={searchPlaces}
                    searchAddresses={searchAddresses}
                    action={updateOrganization.bind(null, organization.id)}
                    initialValues={organizationFormValues(organization)}
                />
            </AccountSection>
        </div>
    );
}

import Link from 'next/link';

import { AccountSection } from '@/components/account';
import { searchAddresses, searchPlaces } from '@/components/address/actions';
import { pageMetadata } from '@/lib/share/metadata';

import { OrganizationForm } from '../_components/OrganizationForm';
import { organizationFormValues } from '../_lib/schemas';
import { createOrganization } from '../actions';

export const metadata = pageMetadata('new-brand-space');

/**
 * New organization — `/account/brand-spaces/new`
 *
 * Creates the organization, then redirects to its edit page where the owner
 * adds a logo and cover (FR-17).
 */
export default function NewOrganizationPage() {
    return (
        <div className="flex flex-col gap-6">
            <Link
                href="/account/brand-spaces"
                className="text-link self-start"
            >
                All your Brand Spaces
            </Link>
            <AccountSection
                title="Add a Brand Space"
                description="Start with the essentials. You can add a logo and cover image once it's added."
            >
                <OrganizationForm
                    mode="create"
                    action={createOrganization}
                    searchPlaces={searchPlaces}
                    searchAddresses={searchAddresses}
                    initialValues={organizationFormValues()}
                />
            </AccountSection>
        </div>
    );
}

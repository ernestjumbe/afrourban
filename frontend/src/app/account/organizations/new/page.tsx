import Link from 'next/link';

import { AccountSection } from '@/components/account';
import { pageMetadata } from '@/lib/share/metadata';

import { OrganizationForm } from '../_components/OrganizationForm';
import { organizationFormValues } from '../_lib/schemas';
import { createOrganization, searchPlaces } from '../actions';

export const metadata = pageMetadata('new-organization');

/**
 * New organization — `/account/organizations/new`
 *
 * Creates the organization, then redirects to its edit page where the owner
 * adds a logo and cover (FR-17).
 */
export default function NewOrganizationPage() {
    return (
        <div className="flex flex-col gap-6">
            <Link
                href="/account/organizations"
                className="text-link self-start"
            >
                All organizations
            </Link>
            <AccountSection
                title="New organization"
                description="Start with the essentials. You can add a logo and cover image once it's created."
            >
                <OrganizationForm
                    mode="create"
                    action={createOrganization}
                    searchPlaces={searchPlaces}
                    initialValues={organizationFormValues()}
                />
            </AccountSection>
        </div>
    );
}

import Link from 'next/link';

import type { AccountDeletionStatus } from '@/lib/auth/django';

import { DeleteOrganizationForm } from './delete-organization-form';

type DeletionBlockersProps = {
    blockers: AccountDeletionStatus['blockers'];
};

const BLOCKER_COPY: Record<string, { title: string; body: string }> = {
    admin_managed: {
        title: 'Staff accounts are removed by a site administrator.',
        body: 'Ask a superuser to schedule the deletion for you. They can do it from the user admin, and you will get the same email with a link to undo it.',
    },
    last_superuser: {
        title: 'You are the last superuser.',
        body: 'Give another active account superuser status in the Django admin first, so the site is never left without one.',
    },
    owns_organizations: {
        title: 'You still own organizations.',
        body: 'Delete each one below before you delete your account. Deleting an organization also deletes its events, right away.',
    },
};

/**
 * What stops the account from being deleted, in plain language.
 * Server component; each organization row gets its own client form.
 */
export function DeletionBlockers({ blockers }: DeletionBlockersProps) {
    // Organization blockers carry their own actions; the others need a way out.
    const hasOnlyAdminBlockers = blockers.every((blocker) => !blocker.organizations?.length);

    return (
        <>
        <ul className="account-blockers">
            {blockers.map((blocker) => {
                const copy = BLOCKER_COPY[blocker.code] ?? {
                    title: 'Something still blocks deleting your account.',
                    body: 'Contact us and we will help.',
                };

                return (
                    <li key={blocker.code} className="account-blocker">
                        <p className="account-blocker__title">{copy.title}</p>
                        <p className="account-blocker__body">{copy.body}</p>

                        {blocker.organizations && blocker.organizations.length > 0 && (
                            <ul className="account-organizations">
                                {blocker.organizations.map((organization) => (
                                    <li key={organization.id} className="account-organization">
                                        <DeleteOrganizationForm organization={organization} />
                                    </li>
                                ))}
                            </ul>
                        )}
                    </li>
                );
            })}
        </ul>
        {hasOnlyAdminBlockers && (
            <div className="account-actions account-panel__spaced">
                <Link href="/" className="account-text-button">
                    Back to AfroUrban
                </Link>
            </div>
        )}
        </>
    );
}

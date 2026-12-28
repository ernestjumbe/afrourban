import Link from 'next/link';
import { Plus } from 'lucide-react';

import { auth } from '@/auth';
import { FormMessage } from '@/components/account';
import { deriveInitials } from '@/components/account/identity-header';
import { buttonClassName } from '@/components/account/styles';
import { djangoGet } from '@/lib/api/django-client';
import { displayFontClass } from '@/lib/display-font';

import { TownPrompt } from './_components/TownPrompt';
import {
    needsTown,
    organizationAddress,
    OrganizationListSchema,
    organizationTypeLabel,
    parseOrganizationId,
    type Organization,
} from './_lib/schemas';
import { publicMediaUrl } from '@/lib/api/media';
import { pageMetadata } from '@/lib/share/metadata';

export const metadata = pageMetadata('your-brand-spaces');

type OrganizationsPageProps = {
    searchParams: Promise<{ page?: string | string[] }>;
};

function pageHref(page: number): string {
    return page <= 1 ? '/account/brand-spaces' : `/account/brand-spaces?page=${page}`;
}

function OrganizationRow({ organization, askForTown }: { organization: Organization; askForTown: boolean }) {
    const location = organization.is_online_only ? 'Online only' : organizationAddress(organization).join(', ');
    const logoUrl = publicMediaUrl(organization.logo_small_url ?? organization.logo_url);

    return (
        <li className="flex flex-col gap-5 bg-surface p-5 sm:flex-row sm:items-center">
            <div className="portrait h-20 w-20 text-[26px]">
                {logoUrl ? (
                    // eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host
                    <img src={logoUrl} alt={`${organization.name} logo`} />
                ) : (
                    <span aria-hidden="true">{deriveInitials(organization.name)}</span>
                )}
            </div>

            <div className="min-w-0 flex-1">
                <h3 className={`heading-sm ${displayFontClass(organization.name)}`}>{organization.name}</h3>
                <p className="mt-1.5 mb-0 text-[17px] text-ink-muted">
                    {organizationTypeLabel(organization.organization_type)}
                    {location ? <span className="block truncate">{location}</span> : null}
                </p>
                {askForTown ? <TownPrompt organization={organization} /> : null}
            </div>

            <Link href={`/account/brand-spaces/${organization.id}/edit`} className={`${buttonClassName('secondary')} shrink-0`}>
                Edit
                <span className="sr-only"> {organization.name}</span>
            </Link>
        </li>
    );
}

/**
 * Organizations list — `/account/brand-spaces`
 *
 * Server Component: lists the organizations the signed-in user owns
 * (`owner_scope=mine`), paginated with the API's `next`/`previous` (FR-13).
 */
export default async function OrganizationsPage({ searchParams }: OrganizationsPageProps) {
    const rawPage = (await searchParams).page;
    const page = parseOrganizationId(Array.isArray(rawPage) ? rawPage[0] : rawPage) ?? 1;
    const [session, result] = await Promise.all([
        auth(),
        djangoGet(`/organizations/?owner_scope=mine&page=${page}`, OrganizationListSchema),
    ]);

    return (
        <section aria-labelledby="organizations-heading" className="flex flex-col gap-8">
            <header className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
                <div className="max-w-xl">
                    <h2
                        id="organizations-heading"
                        className="heading"
                    >
                        Your Brand Spaces
                    </h2>
                    <p className="reading mt-2">
                        The salons, kitchens, crews and communities you run on AfroUrban.
                    </p>
                </div>
                <Link href="/account/brand-spaces/new" className={`${buttonClassName('primary')} shrink-0`}>
                    <Plus aria-hidden="true" className="h-5 w-5" />
                    Add a Brand Space
                </Link>
            </header>

            {!result.ok ? (
                <FormMessage status="error" message={result.message} />
            ) : result.data.results.length === 0 ? (
                <div className="grid gap-6">
                    <div aria-hidden="true" className="threads h-24" />
                    <p className="heading-sm">
                        {page > 1 ? 'No Brand Spaces on this page.' : "You haven't added a Brand Space yet."}
                    </p>
                    <p className="reading">
                        {page > 1 ? (
                            <Link href={pageHref(1)} className="text-link">
                                Back to the first page
                            </Link>
                        ) : (
                            'Add one to give it a home in the directory.'
                        )}
                    </p>
                </div>
            ) : (
                <>
                    <ul className="m-0 flex list-none flex-col gap-[3px] p-0">
                        {result.data.results.map((organization) => (
                            <OrganizationRow
                                key={organization.id}
                                organization={organization}
                                askForTown={needsTown(organization, session?.user?.id)}
                            />
                        ))}
                    </ul>

                    {result.data.previous || result.data.next ? (
                        <nav aria-label="Brand Space pages" className="flex items-center justify-between gap-4">
                            {result.data.previous ? (
                                <Link href={pageHref(page - 1)} rel="prev" className={buttonClassName('secondary')}>
                                    Previous
                                </Link>
                            ) : (
                                <span />
                            )}
                            <span className="text-ink-muted">Page {page}</span>
                            {result.data.next ? (
                                <Link href={pageHref(page + 1)} rel="next" className={buttonClassName('secondary')}>
                                    Next
                                </Link>
                            ) : (
                                <span />
                            )}
                        </nav>
                    ) : null}
                </>
            )}
        </section>
    );
}

import type { Metadata } from 'next';
import Link from 'next/link';
import { Plus } from 'lucide-react';

import { FormMessage } from '@/components/account';
import { deriveInitials } from '@/components/account/identity-header';
import { accountTokens, buttonClassName } from '@/components/account/styles';
import { djangoGet } from '@/lib/api/django-client';

import { OrganizationListSchema, organizationTypeLabel, parseOrganizationId, type Organization } from './_lib/schemas';
import { publicMediaUrl } from '@/lib/api/media';

export const metadata: Metadata = {
    title: 'Organizations',
};

type OrganizationsPageProps = {
    searchParams: Promise<{ page?: string | string[] }>;
};

const chipClassName =
    'inline-flex items-center rounded-full border border-[var(--color-terracotta)]/40 bg-[var(--bg-tag)] px-3 py-1 text-[10.5px] font-bold uppercase tracking-[1.5px] text-[var(--color-terracotta)]';

function pageHref(page: number): string {
    return page <= 1 ? '/account/organizations' : `/account/organizations?page=${page}`;
}

function OrganizationCard({ organization }: { organization: Organization }) {
    const location = organization.is_online_only ? 'Online only' : (organization.physical_address ?? '');

    return (
        <li
            className={`flex flex-col gap-5 rounded-[24px] border ${accountTokens.border} ${accountTokens.cardBg} p-5 transition-colors duration-200 hover:border-[var(--color-gold)]/30 sm:flex-row sm:items-center md:p-6`}
        >
            <div className="relative h-16 w-16 shrink-0 overflow-hidden rounded-[16px] bg-[#1f1f1f]">
                {publicMediaUrl(organization.logo_url) ? (
                    // eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host
                    <img src={publicMediaUrl(organization.logo_url) ?? undefined} alt={`${organization.name} logo`} className="h-full w-full object-cover" />
                ) : (
                    <span
                        aria-hidden="true"
                        className="flex h-full w-full items-center justify-center font-[family-name:var(--font-display)] text-[22px] font-bold text-[var(--color-gold)]"
                    >
                        {deriveInitials(organization.name)}
                    </span>
                )}
                <span aria-hidden="true" className="pointer-events-none absolute inset-0 rounded-[16px] ring-1 ring-inset ring-[var(--color-gold)]/30" />
            </div>

            <div className="min-w-0 flex-1">
                <h3 className={`m-0 break-words font-[family-name:var(--font-display)] text-[22px] font-bold leading-tight ${accountTokens.text}`}>
                    {organization.name}
                </h3>
                <div className="mt-2 flex flex-wrap items-center gap-3">
                    <span className={chipClassName}>{organizationTypeLabel(organization.organization_type)}</span>
                    {location ? <span className={`truncate text-[13px] ${accountTokens.textMuted}`}>{location}</span> : null}
                </div>
            </div>

            <Link href={`/account/organizations/${organization.id}/edit`} className={`${buttonClassName('secondary')} shrink-0`}>
                Edit
                <span className="sr-only"> {organization.name}</span>
            </Link>
        </li>
    );
}

/**
 * Organizations list — `/account/organizations`
 *
 * Server Component: lists the organizations the signed-in user owns
 * (`owner_scope=mine`), paginated with the API's `next`/`previous` (FR-13).
 */
export default async function OrganizationsPage({ searchParams }: OrganizationsPageProps) {
    const rawPage = (await searchParams).page;
    const page = parseOrganizationId(Array.isArray(rawPage) ? rawPage[0] : rawPage) ?? 1;
    const result = await djangoGet(`/organizations/?owner_scope=mine&page=${page}`, OrganizationListSchema);

    return (
        <section aria-labelledby="organizations-heading" className="flex flex-col gap-8">
            <header className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
                <div className="max-w-xl">
                    <h2
                        id="organizations-heading"
                        className={`m-0 font-[family-name:var(--font-display)] text-[30px] font-bold leading-[1.1] tracking-[-0.3px] md:text-[36px] ${accountTokens.text}`}
                    >
                        Your organizations
                    </h2>
                    <p className={`mt-2 mb-0 text-[14px] leading-6 ${accountTokens.textMuted}`}>
                        The salons, kitchens, crews and communities you run on AfroUrban.
                    </p>
                </div>
                <Link href="/account/organizations/new" className={`${buttonClassName('primary')} shrink-0`}>
                    <Plus aria-hidden="true" className="h-4 w-4" />
                    New organization
                </Link>
            </header>

            {!result.ok ? (
                <FormMessage status="error" message={result.message} />
            ) : result.data.results.length === 0 ? (
                <div className={`rounded-[24px] border border-dashed ${accountTokens.borderStrong} px-6 py-12 text-center`}>
                    <p className={`m-0 font-[family-name:var(--font-display)] text-[22px] ${accountTokens.text}`}>
                        {page > 1 ? 'No organizations on this page.' : "You haven't added an organization yet."}
                    </p>
                    <p className={`mt-2 mb-0 text-[14px] ${accountTokens.textMuted}`}>
                        {page > 1 ? (
                            <Link href={pageHref(1)} className="text-[var(--color-gold)] underline-offset-4 hover:underline">
                                Back to the first page
                            </Link>
                        ) : (
                            'Create one to give your business a home in the directory.'
                        )}
                    </p>
                </div>
            ) : (
                <>
                    <ul className="m-0 flex list-none flex-col gap-4 p-0">
                        {result.data.results.map((organization) => (
                            <OrganizationCard key={organization.id} organization={organization} />
                        ))}
                    </ul>

                    {result.data.previous || result.data.next ? (
                        <nav aria-label="Organization pages" className="flex items-center justify-between gap-4">
                            {result.data.previous ? (
                                <Link href={pageHref(page - 1)} rel="prev" className={buttonClassName('secondary')}>
                                    Previous
                                </Link>
                            ) : (
                                <span />
                            )}
                            <span className={`text-[11px] font-bold uppercase tracking-[1.5px] ${accountTokens.textSubtle}`}>
                                Page {page}
                            </span>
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

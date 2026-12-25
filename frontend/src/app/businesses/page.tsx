import type { Metadata } from 'next';
import Link from 'next/link';

import { EmptyPage } from '@/components/empty-page';
import { ListPage, ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { parsePage } from '@/lib/pagination';
import { BUSINESS_KINDS } from '@/lib/topics';

import { OrganizationListSchema } from '../account/organizations/_lib/schemas';
import { BusinessFilterForm } from './_components/BusinessFilterForm';
import { KindRows } from './_components/KindRows';

export const metadata: Metadata = {
    title: 'Businesses',
    description: 'African-owned and African-inspired businesses, wherever they are.',
    // The list needs an account, so there is nothing here for a search engine.
    robots: { index: false },
};

type BusinessesPageProps = {
    searchParams: Promise<{ page?: string | string[]; search?: string | string[]; kind?: string | string[] }>;
};

const first = (value: string | string[] | undefined) => (Array.isArray(value) ? value[0] : value)?.trim() ?? '';

const addBusiness = (
    <Link href="/account/organizations/new" className="btn">
        Add your business
    </Link>
);

/** `/businesses`: every organization, or those that match `?search=` and `?kind=`, for signed-in users. */
export default async function BusinessesPage({ searchParams }: BusinessesPageProps) {
    if (!(await readAccessToken())) {
        return <ListSignIn title="Businesses" body="Log in to see the businesses, or to add your own." path="/businesses" />;
    }

    const params = await searchParams;
    const page = parsePage(params.page);
    const search = first(params.search);
    // A kind the page never offers counts as no filter.
    const kind = BUSINESS_KINDS.find(({ value }) => value === first(params.kind));
    const filters = { search, kind: kind?.value ?? '' };
    const query = new URLSearchParams({
        ordering: 'name',
        page: String(page),
        ...(search ? { search } : {}),
        ...(kind ? { kind: kind.value } : {}),
    });
    const result = await djangoGet(`/organizations/?${query}`, OrganizationListSchema);

    if (result.ok && result.data.count === 0 && !search && !kind) {
        return (
            <EmptyPage title="Businesses" body="No businesses are listed yet. If you run one, you can add it now.">
                {addBusiness}
            </EmptyPage>
        );
    }

    const addSection = (
        <section className="list-page__add">
            <div>
                <h2 className="heading">Run something? Put it on the cloth.</h2>
                <p className="reading">Add your business and it shows up on this page.</p>
            </div>
            {addBusiness}
        </section>
    );

    if (result.ok && result.data.count === 0) {
        const body = search
            ? `No business matches “${search}”${kind ? ` in ${kind.name}` : ''}. Try another word or place${kind ? ', or all kinds' : ''}.`
            : `There are no businesses in ${kind?.name} yet.`;

        return (
            <EmptyPage title="Businesses" body={body}>
                <BusinessFilterForm {...filters} />
            </EmptyPage>
        );
    }

    return (
        <ListPage
            title="Who cooks it, cuts it, sews it, plays it"
            body="African-owned and African-inspired businesses, crews and communities, from A to Z in each row."
            path="/businesses"
            page={page}
            filters={filters}
            result={result}
            aside={<BusinessFilterForm {...filters} />}
            renderItems={(businesses) => <KindRows businesses={businesses} />}
        >
            {addSection}
        </ListPage>
    );
}

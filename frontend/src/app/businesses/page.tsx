import type { Metadata } from 'next';
import Form from 'next/form';
import Link from 'next/link';

import { EmptyPage } from '@/components/empty-page';
import { ListPage, ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { parsePage } from '@/lib/pagination';

import { OrganizationListSchema } from '../account/organizations/_lib/schemas';
import { KindRows } from './_components/KindRows';

export const metadata: Metadata = {
    title: 'Businesses',
    description: 'African-owned and African-inspired businesses, starting in Scandinavia.',
    // The list needs an account, so there is nothing here for a search engine.
    robots: { index: false },
};

type BusinessesPageProps = {
    searchParams: Promise<{ page?: string | string[]; search?: string | string[] }>;
};

const addBusiness = (
    <Link href="/account/organizations/new" className="btn">
        Add your business
    </Link>
);

function SearchField({ search }: { search: string }) {
    return (
        <Form action="/businesses" role="search" className="list-search">
            <label htmlFor="business-search">Search businesses</label>
            <div className="list-search__row">
                {/* The key resets the field when the search in the address changes. */}
                <input key={search} id="business-search" name="search" type="search" defaultValue={search} placeholder="Braids" />
                <button type="submit" className="btn btn-line">
                    Search
                </button>
            </div>
        </Form>
    );
}

/** `/businesses`: every organization, or those that match `?search=`, for signed-in users. */
export default async function BusinessesPage({ searchParams }: BusinessesPageProps) {
    if (!(await readAccessToken())) {
        return <ListSignIn title="Businesses" body="Log in to see the businesses, or to add your own." path="/businesses" />;
    }

    const params = await searchParams;
    const page = parsePage(params.page);
    const search = (Array.isArray(params.search) ? params.search[0] : params.search)?.trim() ?? '';
    const query = new URLSearchParams({ ordering: 'name', page: String(page), ...(search ? { search } : {}) });
    const result = await djangoGet(`/organizations/?${query}`, OrganizationListSchema);

    if (result.ok && result.data.count === 0 && !search) {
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
        return (
            <EmptyPage title="Businesses" body={`No business matches “${search}”. Try another word.`}>
                <SearchField search={search} />
                <Link href="/businesses" className="btn btn-line">
                    See all businesses
                </Link>
            </EmptyPage>
        );
    }

    return (
        <ListPage
            title="Who cooks it, cuts it, sews it, plays it"
            body="African-owned and African-inspired businesses, crews and communities, from A to Z in each row."
            path="/businesses"
            page={page}
            filters={{ search }}
            result={result}
            aside={<SearchField search={search} />}
            renderItems={(businesses) => <KindRows businesses={businesses} />}
        >
            {addSection}
        </ListPage>
    );
}

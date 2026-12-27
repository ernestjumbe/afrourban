import Link from 'next/link';

import { FormMessage } from '@/components/account/form-message';
import { PageLinks } from '@/components/list-page';
import { PeopleSection, type PeopleKind } from '@/components/members/PeopleSection';
import { djangoGet } from '@/lib/api/django-client';
import { memberPath } from '@/lib/members/paths';
import { MemberListSchema, PrivacySchema } from '@/lib/members/schemas';
import { parsePage } from '@/lib/pagination';
import { pageMetadata } from '@/lib/share/metadata';

import { NoProfile } from '../_components/NoProfile';

export const metadata = pageMetadata('account-followers');

const PATH = '/account/followers';

type FollowersPageProps = {
    /** Each list has its own page number. */
    searchParams: Promise<Partial<Record<PeopleKind, string | string[]>>>;
};

const people = (count: number) => (count === 1 ? '1 person' : `${count} people`);

/** `/account/followers`: requests to answer, followers, and the people the member follows. */
export default async function AccountFollowersPage({ searchParams }: FollowersPageProps) {
    // The username in the session can be out of date, so Django says which one it is.
    const privacy = await djangoGet('/members/me/privacy/', PrivacySchema);

    if (!privacy.ok) {
        return <NoProfile title="Followers" failure={privacy} />;
    }

    const query = await searchParams;
    const me = encodeURIComponent(privacy.data.username);
    const { is_private: isPrivate } = privacy.data;
    const pages = { requests: parsePage(query.requests), followers: parsePage(query.followers), following: parsePage(query.following) };
    const [requests, followers, following] = await Promise.all([
        djangoGet(`/members/me/requests/?page=${pages.requests}`, MemberListSchema),
        djangoGet(`/members/${me}/followers/?page=${pages.followers}`, MemberListSchema),
        djangoGet(`/members/${me}/following/?page=${pages.following}`, MemberListSchema),
    ]);

    // Going to another page of one list keeps the pages of the others.
    const otherPages = Object.fromEntries(Object.entries(pages).filter(([, page]) => page > 1).map(([kind, page]) => [kind, String(page)]));

    // A public profile has no requests, so there is nothing to answer or explain.
    const hasNoRequests = !isPrivate && requests.ok && requests.data.count === 0;
    const lists = [
        {
            kind: 'requests' as const,
            title: 'Requests',
            result: requests,
            describe: (count: number) => (count > 0 ? `${people(count)} ${count === 1 ? 'asks' : 'ask'} to follow you.` : undefined),
            empty: 'Nobody is waiting for an answer.',
        },
        {
            kind: 'followers' as const,
            title: 'Followers',
            result: followers,
            describe: (count: number) => (count > 0 ? `${people(count)} ${count === 1 ? 'follows' : 'follow'} you. You can invite them to a quiz.` : undefined),
            empty: 'Nobody follows you yet. Share the link to your profile.',
        },
        {
            kind: 'following' as const,
            title: 'Following',
            result: following,
            describe: (count: number) => (count > 0 ? `You follow ${people(count)}.` : undefined),
            empty: 'You do not follow anyone yet. Search for people you know.',
        },
    ];

    return (
        <div className="flex flex-col gap-8">
            <p className="reading">
                <Link href={memberPath(privacy.data.username)} className="text-link">
                    See your profile
                </Link>{' '}
                or{' '}
                <Link href="/account/privacy" className="text-link">
                    choose what people see
                </Link>
                .
            </p>
            {lists.filter(({ kind }) => kind !== 'requests' || !hasNoRequests).map(({ kind, title, result, describe, empty }) =>
                result.ok ? (
                    <PeopleSection
                        key={kind}
                        kind={kind}
                        title={title}
                        description={describe(result.data.count)}
                        empty={result.data.count > 0 ? 'There is nobody on this page of the list.' : empty}
                        members={result.data.results}
                        isPrivate={isPrivate}
                    >
                        <PageLinks path={PATH} page={pages[kind]} filters={otherPages} param={kind} label={title} result={result.data} />
                    </PeopleSection>
                ) : (
                    <section key={kind} className="panel">
                        <h2 className="heading-sm mb-6">{title}</h2>
                        <FormMessage status="error" message={result.message} />
                    </section>
                ),
            )}
        </div>
    );
}

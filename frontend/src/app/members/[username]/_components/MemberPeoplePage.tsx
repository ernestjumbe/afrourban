import Link from 'next/link';
import { notFound } from 'next/navigation';

import { ListPage } from '@/components/list-page';
import { FollowButton } from '@/components/members/FollowButton';
import { MemberRow } from '@/components/members/MemberRow';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { memberPath, parseUsername } from '@/lib/members/paths';
import { MemberListSchema } from '@/lib/members/schemas';
import { parsePage } from '@/lib/pagination';

import { ProfileSignIn } from './ProfileSignIn';

const TEXTS = {
    following: { title: 'Following', body: (who: string) => `People ${who} follows.`, empty: 'Nobody to show here yet.' },
    followers: { title: 'Followers', body: (who: string) => `People who follow ${who}.`, empty: 'Nobody to show here yet.' },
};

export type MemberListPageProps = {
    params: Promise<{ username: string }>;
    searchParams: Promise<{ page?: string | string[]; kind?: string | string[] }>;
};

/** Everyone in one of a member's two lists. A list the viewer may not see is a 404. */
export async function MemberPeoplePage({ params, searchParams, direction }: MemberListPageProps & { direction: 'following' | 'followers' }) {
    const username = parseUsername((await params).username);

    if (!(await readAccessToken())) {
        return <ProfileSignIn path={memberPath(username ?? '', direction)} />;
    }

    if (!username) {
        notFound();
    }

    const page = parsePage((await searchParams).page);
    const result = await djangoGet(`/members/${encodeURIComponent(username)}/${direction}/?page=${page}`, MemberListSchema);

    if (!result.ok && result.status === 404) {
        notFound();
    }

    const { title, body, empty } = TEXTS[direction];

    return (
        <div className="detail">
            <Link href={memberPath(username)} className="text-link detail__back">
                Back to the profile
            </Link>
            <ListPage
                title={title}
                body={body(username)}
                path={memberPath(username, direction)}
                page={page}
                result={result}
                empty={<p className="reading">{empty}</p>}
                renderItems={(members) => (
                    <ul className="member-rows">
                        {members.map((member) => (
                            <MemberRow key={member.username} member={member}>
                                <FollowButton member={member} />
                            </MemberRow>
                        ))}
                    </ul>
                )}
            />
        </div>
    );
}

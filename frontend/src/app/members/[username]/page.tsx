import type { ReactNode } from 'react';
import Link from 'next/link';
import { notFound } from 'next/navigation';

import { FormMessage } from '@/components/account/form-message';
import { IdentityHeader } from '@/components/account/identity-header';
import { CopyLink } from '@/components/members/CopyLink';
import { FollowButton } from '@/components/members/FollowButton';
import { MemberRow } from '@/components/members/MemberRow';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';
import { memberPath, parseUsername } from '@/lib/members/paths';
import { MemberProfileSchema, type MemberProfile, type MemberSummary, type PartSetting, type QuizRow } from '@/lib/members/schemas';
import { pageMetadata } from '@/lib/share/metadata';

import { BookmarkedEvents } from './_components/BookmarkedEvents';
import { ProfileHeader } from './_components/ProfileHeader';
import { ProfileSignIn } from './_components/ProfileSignIn';
import { QuizRows } from './_components/QuizRows';
import { SavedQuizzes } from './_components/SavedQuizzes';

// The tags name nobody: a shared link must not say who has an account.
export const metadata = pageMetadata('member', { robots: { index: false } });

type PartProps<T> = {
    title: string;
    part: { count: number; results: T[] } | null;
    /** Where all of them are. */
    href: string;
    empty: string;
    /** On one's own page: others do not see this part. */
    isHidden: boolean;
    renderItems: (items: T[]) => ReactNode;
};

/** One part of the profile with its first items. Nothing at all when the viewer may not see it. */
function Part<T>({ title, part, href, empty, isHidden, renderItems }: PartProps<T>) {
    if (!part) {
        return null;
    }

    return (
        <section aria-label={title} className="profile-part">
            <div>
                <h2 className="heading">{title}</h2>
                {isHidden ? <p className="reading">Only you see this.</p> : null}
            </div>
            {part.results.length > 0 ? renderItems(part.results) : <p className="reading">{empty}</p>}
            {part.count > part.results.length ? (
                <Link href={href} className="text-link text-link--tall justify-self-start">
                    See all {part.count}
                    <span className="sr-only"> in {title}</span>
                </Link>
            ) : null}
        </section>
    );
}

function Parts({ member }: { member: MemberProfile }) {
    const { username, settings } = member;
    const isHidden = (setting: PartSetting) => settings !== null && !settings[setting];
    const quizRows = (quizzes: QuizRow[]) => <QuizRows quizzes={quizzes} />;
    const people = (members: MemberSummary[]) => (
        <ul className="member-rows">
            {members.map((person) => (
                <MemberRow key={person.username} member={person}>
                    <FollowButton member={person} />
                </MemberRow>
            ))}
        </ul>
    );

    return (
        <>
            <Part
                title="Quizzes played alone"
                part={member.solo_quizzes}
                href={`${memberPath(username, 'quizzes')}?kind=solo`}
                empty="No quizzes yet."
                isHidden={isHidden('show_solo_quizzes')}
                renderItems={quizRows}
            />
            <Part
                title="Quizzes played with others"
                part={member.group_quizzes}
                href={`${memberPath(username, 'quizzes')}?kind=together`}
                empty="No quizzes yet."
                isHidden={isHidden('show_group_quizzes')}
                renderItems={quizRows}
            />
            <Part
                title="Following"
                part={member.following}
                href={memberPath(username, 'following')}
                empty="Nobody to show here yet."
                isHidden={isHidden('show_following')}
                renderItems={people}
            />
            <Part
                title="Followers"
                part={member.followers}
                href={memberPath(username, 'followers')}
                empty="Nobody to show here yet."
                isHidden={isHidden('show_followers')}
                renderItems={people}
            />
        </>
    );
}

/** Said when the viewer sees no part at all. */
function nothingText(member: MemberProfile): string {
    if (!member.is_private || member.follow_state === 'following') {
        return `${member.name} has not chosen to show anything yet.`;
    }

    if (member.follow_state === null) {
        return 'This profile is private.';
    }

    return member.follow_state === 'requested'
        ? 'This profile is private. You see more when your request is accepted.'
        : 'This profile is private. Ask to follow to see more.';
}

/** `/members/[username]`: what the viewer may see of a member. Django decides what that is. */
export default async function MemberPage({ params }: { params: Promise<{ username: string }> }) {
    const username = parseUsername((await params).username);

    if (!(await readAccessToken())) {
        return <ProfileSignIn path={memberPath(username ?? '')} />;
    }

    if (!username) {
        notFound();
    }

    const result = await djangoGet(`/members/${encodeURIComponent(username)}/`, MemberProfileSchema);

    if (!result.ok) {
        if (result.status === 404) {
            notFound();
        }

        return <FormMessage status="error" message={result.message} />;
    }

    const member = result.data;
    const isSelf = member.follow_state === 'self';
    // Nothing is even asked for on someone else's page.
    const [savedQuizzes, bookmarkedEvents] = await Promise.all([
        isSelf ? SavedQuizzes() : null,
        isSelf && EVENTS_AND_BRAND_SPACES_ENABLED ? BookmarkedEvents() : null,
    ]);
    const showsNothing = member.settings !== null && !Object.values(member.settings).some(Boolean);
    const seesNothing = !member.solo_quizzes && !member.group_quizzes && !member.following && !member.followers;
    const caption = [member.name === member.username ? '' : member.username, member.is_private ? 'Private profile' : ''].filter(Boolean).join(', ');

    return (
        <div className="detail profile-page">
            {isSelf ? (
                <IdentityHeader title={member.name} headingLevel="h1" caption={caption} imageUrl={member.avatar}>
                    <Link href="/account/profile" className="btn">
                        Edit profile
                    </Link>
                    <Link href="/account/privacy" className="btn btn-line">
                        Choose what people see
                    </Link>
                    <CopyLink path={memberPath(member.username)} />
                </IdentityHeader>
            ) : (
                <ProfileHeader member={member} caption={caption} />
            )}
            {member.bio ? <p className="reading profile-page__bio">{member.bio}</p> : null}
            {savedQuizzes}
            {bookmarkedEvents}
            {showsNothing ? (
                <p className="reading">
                    Nobody else sees the parts below yet.{' '}
                    <Link href="/account/privacy" className="text-link">
                        Turn on what you want to show
                    </Link>
                </p>
            ) : null}
            {seesNothing ? <p className="reading">{nothingText(member)}</p> : <Parts member={member} />}
        </div>
    );
}

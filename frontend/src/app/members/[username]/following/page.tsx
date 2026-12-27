import { pageMetadata } from '@/lib/share/metadata';

import { MemberPeoplePage, type MemberListPageProps } from '../_components/MemberPeoplePage';

export const metadata = pageMetadata('member-list', { title: 'Following', robots: { index: false } });

/** `/members/[username]/following` */
export default function FollowingPage(props: MemberListPageProps) {
    return MemberPeoplePage({ ...props, direction: 'following' });
}

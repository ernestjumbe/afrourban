import { pageMetadata } from '@/lib/share/metadata';

import { MemberPeoplePage, type MemberListPageProps } from '../_components/MemberPeoplePage';

export const metadata = pageMetadata('member-list', { title: 'Followers', robots: { index: false } });

/** `/members/[username]/followers` */
export default function FollowersPage(props: MemberListPageProps) {
    return MemberPeoplePage({ ...props, direction: 'followers' });
}

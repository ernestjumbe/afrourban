import { FollowButton } from '@/components/members/FollowButton';
import { MemberRow } from '@/components/members/MemberRow';
import type { MemberSummary } from '@/lib/members/schemas';

/** People, each with a follow button. */
export function PeopleRows({ people }: { people: MemberSummary[] }) {
    return (
        <ul className="member-rows">
            {people.map((person) => (
                <MemberRow key={person.username} member={person}>
                    <FollowButton member={person} />
                </MemberRow>
            ))}
        </ul>
    );
}

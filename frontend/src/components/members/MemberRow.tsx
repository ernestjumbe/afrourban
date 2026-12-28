import type { ReactNode } from 'react';
import Link from 'next/link';

import { deriveInitials } from '@/components/account/identity-header';
import { displayFontClass } from '@/lib/display-font';
import { memberPath } from '@/lib/members/paths';
import type { MemberSummary } from '@/lib/members/schemas';

type MemberRowProps = {
    member: Pick<MemberSummary, 'username' | 'name' | 'avatar' | 'avatar_small'>;
    /** False where a tap on the name must not leave the page, as in a game. */
    hasLink?: boolean;
    /** What can be done about this person. */
    children?: ReactNode;
};

/** A round picture, or initials without one. The name is always beside it. */
export function MemberPicture({ member }: Pick<MemberRowProps, 'member'>) {
    return (
        <span aria-hidden="true" className="portrait portrait--circle member-row__picture">
            {member.avatar ? (
                // eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host
                <img src={member.avatar_small ?? member.avatar} alt="" />
            ) : (
                deriveInitials(member.name)
            )}
        </span>
    );
}

/** One person in a list: picture, name, username, and buttons. Put rows in `<ul className="member-rows">`. */
export function MemberRow({ member, hasLink = true, children }: MemberRowProps) {
    const className = `member-row__name ${displayFontClass(member.name)}`;

    return (
        <li className="member-row">
            <MemberPicture member={member} />
            <div className="member-row__who">
                {hasLink ? (
                    <Link href={memberPath(member.username)} className={className}>
                        {member.name}
                    </Link>
                ) : (
                    <span className={className}>{member.name}</span>
                )}
                {member.name === member.username ? null : <span className="member-row__username">{member.username}</span>}
            </div>
            {children ? <div className="member-row__actions">{children}</div> : null}
        </li>
    );
}

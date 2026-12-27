import Link from 'next/link';

import { FollowButton } from '@/components/members/FollowButton';
import { displayFontClass } from '@/lib/display-font';
import { memberPath } from '@/lib/members/paths';

import type { LoadInTurn } from '../_lib/action-result';
import type { GameResult } from '../_lib/schemas';

/** The other players who have a page. Not in the ranking itself, so that its rows stay even. */
export function FollowPlayers({ results, load }: { results: GameResult[]; load: LoadInTurn }) {
    const others = results.flatMap(({ name, member }) => (member && member.follow_state !== 'self' ? { ...member, name } : []));

    if (others.every((player) => player.follow_state === 'following')) {
        return null;
    }

    return (
        <section aria-labelledby="follow-players-title" className="follow-players">
            <h2 id="follow-players-title" className="heading-sm">
                Follow the people you played with
            </h2>
            <ul className="member-rows">
                {others.map((player) => (
                    <li key={player.username} className="member-row">
                        <div className="member-row__who">
                            <Link href={memberPath(player.username)} className={`member-row__name ${displayFontClass(player.name)}`}>
                                {player.name}
                            </Link>
                        </div>
                        <div className="member-row__actions">
                            <FollowButton member={player} send={load} />
                        </div>
                    </li>
                ))}
            </ul>
        </section>
    );
}

'use client';

import { useRef, useState, type ReactNode } from 'react';
import Link from 'next/link';

import { acceptAction, declineAction } from '@/app/members/actions';
import { ActionButton } from '@/app/quizzes/games/_components/ActionButton';
import { gamePath } from '@/app/quizzes/games/_lib/game-code';
import { FormMessage } from '@/components/account/form-message';
import { FollowButton } from '@/components/members/FollowButton';
import { MemberPicture } from '@/components/members/MemberRow';
import { displayFontClass } from '@/lib/display-font';
import type { MemberActionResult } from '@/lib/members/action-result';
import { memberPath } from '@/lib/members/paths';

import type { NotificationItem, PeopleNews } from '../_lib/schemas';
import { timeAgo } from '../_lib/time-ago';
import { EventActions, EventPicture, EventText } from './EventNews';

type Act = (action: () => Promise<MemberActionResult>, done: string) => Promise<MemberActionResult>;

/** What the member did, after their name. */
function whatHappened({ kind, quiz_title: quiz }: PeopleNews): ReactNode {
    switch (kind) {
        case 'quiz_invite':
            return (
                <>
                    invites you to play <strong className={displayFontClass(quiz ?? '')}>{quiz ?? 'a quiz'}</strong>
                </>
            );
        case 'follow_request':
            return 'asks to follow you';
        case 'request_accepted':
            return 'accepted your request';
        case 'new_follower':
            return 'follows you';
    }
}

function PeopleText({ item }: { item: PeopleNews }) {
    return (
        <p className="notification__text">
            <Link href={memberPath(item.actor.username)} className={`notification__name ${displayFontClass(item.actor.name)}`}>
                {item.actor.name}
            </Link>{' '}
            {whatHappened(item)}
        </p>
    );
}

/** An invite to a game that can still be joined. */
const isOpenInvite = (item: NotificationItem) => item.invite_state === 'open' && item.game_code !== null;

function PeopleActions({ item, isMain, act }: { item: PeopleNews; isMain: boolean; act: Act }) {
    const { actor, game_code: code } = item;

    switch (item.kind) {
        case 'quiz_invite':
            return isOpenInvite(item) && code ? (
                <Link href={gamePath(code)} className={isMain ? 'btn' : 'btn btn-line'}>
                    Go to the game<span className="sr-only"> of {actor.name}</span>
                </Link>
            ) : (
                <span className="member-row__note">{item.invite_state === 'started' ? 'This game has started' : 'This game is over'}</span>
            );
        case 'follow_request':
            return (
                <>
                    <ActionButton
                        label="Accept"
                        about={actor.name}
                        className="btn btn-line"
                        onPress={() => act(() => acceptAction(actor.username), `${actor.name} follows you now.`)}
                    />
                    <ActionButton
                        label="Decline"
                        about={actor.name}
                        className="btn btn-line"
                        onPress={() => act(() => declineAction(actor.username), `You declined ${actor.name}. They are not told.`)}
                    />
                </>
            );
        case 'request_accepted':
            return (
                <Link href={memberPath(actor.username)} className="btn btn-line">
                    See profile<span className="sr-only"> of {actor.name}</span>
                </Link>
            );
        case 'new_follower':
            return <FollowButton member={actor} isBack />;
    }
}

type NotificationRowsProps = {
    notifications: NotificationItem[];
    /** When the server drew the page, so that the browser counts from the same moment. */
    now: number;
    empty: ReactNode;
};

/**
 * The notifications of one page. A request that is answered goes away, so the
 * focus moves to the list, which is there also when nothing is left.
 */
export function NotificationRows({ notifications, now, empty }: NotificationRowsProps) {
    const section = useRef<HTMLElement>(null);
    const [message, setMessage] = useState('');
    // They are marked as read a moment after the page appears. The word stays until the next visit.
    const [unread, setUnread] = useState<ReadonlySet<number>>(new Set());
    const arrived = notifications.filter(({ id, is_read }) => !is_read && !unread.has(id));

    if (arrived.length > 0) {
        setUnread(new Set([...unread, ...arrived.map(({ id }) => id)]));
    }

    // One gold button on a page: the newest game that can be joined.
    const mainId = notifications.find(isOpenInvite)?.id;

    const act: Act = async (action, done) => {
        const result = await action();

        if (result.ok) {
            setMessage(done);
            section.current?.focus();
        }

        return result;
    };

    return (
        <section ref={section} tabIndex={-1} aria-label="Your notifications" className="notifications">
            <FormMessage status="success" message={message} />
            {notifications.length > 0 ? (
                <ul className="member-rows">
                    {notifications.map((item) => (
                        <li key={item.id} className={unread.has(item.id) ? 'member-row notification--unread' : 'member-row'}>
                            {item.actor ? <MemberPicture member={item.actor} /> : <EventPicture item={item} />}
                            <div className="member-row__who">
                                {item.actor ? <PeopleText item={item} /> : <EventText item={item} />}
                                <span className="member-row__note">
                                    {unread.has(item.id) ? <strong className="notification__unread">Unread, </strong> : null}
                                    <time dateTime={item.created_at}>{timeAgo(item.created_at, now)}</time>
                                </span>
                            </div>
                            {item.kind === 'event_removed' ? null : (
                                <div className="member-row__actions">
                                    {item.actor ? <PeopleActions item={item} isMain={item.id === mainId} act={act} /> : <EventActions item={item} />}
                                </div>
                            )}
                        </li>
                    ))}
                </ul>
            ) : (
                empty
            )}
        </section>
    );
}

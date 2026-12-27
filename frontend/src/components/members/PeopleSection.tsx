'use client';

import { useRef, useState, type ReactNode } from 'react';

import { acceptAction, blockAction, declineAction, removeFollowerAction, unblockAction } from '@/app/members/actions';
import { ActionButton } from '@/app/quizzes/games/_components/ActionButton';
import { FormMessage } from '@/components/account/form-message';
import type { MemberActionResult } from '@/lib/members/action-result';
import type { MemberSummary } from '@/lib/members/schemas';

import { FollowButton } from './FollowButton';
import { MemberRow } from './MemberRow';

/** What the list holds, which decides the buttons in each row. */
export type PeopleKind = 'requests' | 'followers' | 'following' | 'blocked';

type PeopleSectionProps = {
    kind: PeopleKind;
    title: string;
    description?: string;
    /** Said instead of the list when nobody is in it. */
    empty: string;
    members: MemberSummary[];
    /** Whether the owner's profile is private, so that a removed follower would have to ask again. */
    isPrivate?: boolean;
    /** Links to the other pages of the list. */
    children?: ReactNode;
};

type RowProps = {
    kind: PeopleKind;
    member: MemberSummary;
    isPrivate: boolean;
    act: (action: () => Promise<MemberActionResult>, done: string) => Promise<MemberActionResult>;
};

export const BLOCK_TEXT =
    'You stop following each other, and neither of you can find or open the other’s profile. They are not told. You can still meet in a game, because anyone with a link can join.';

function RowActions({ kind, member, isPrivate, act }: RowProps) {
    const { username, name } = member;

    if (kind === 'following') {
        return <FollowButton member={member} />;
    }

    if (kind === 'requests') {
        return (
            <>
                <ActionButton
                    label="Accept"
                    about={name}
                    className="btn btn-line"
                    onPress={() => act(() => acceptAction(username), `${name} follows you now.`)}
                />
                <ActionButton
                    label="Decline"
                    about={name}
                    className="btn btn-line"
                    onPress={() => act(() => declineAction(username), `You declined ${name}. They are not told.`)}
                />
            </>
        );
    }

    if (kind === 'blocked') {
        return (
            <ActionButton
                label="Unblock"
                about={name}
                className="btn btn-line"
                onPress={() => act(() => unblockAction(username), `You unblocked ${name}. You do not follow each other.`)}
            />
        );
    }

    return (
        <details className="start-again member-manage">
            <summary className="btn btn-line">
                <span>
                    Manage<span className="sr-only"> {name}</span>
                </span>
            </summary>
            <p className="reading">
                {isPrivate
                    ? 'If you remove them, they are not told. To follow you again they have to ask.'
                    : 'If you remove them, they are not told. Your profile is public, so they can follow you again.'}
            </p>
            <ActionButton label="Remove" about={name} onPress={() => act(() => removeFollowerAction(username), `${name} no longer follows you.`)} />
            <p className="reading">{BLOCK_TEXT}</p>
            <ActionButton label="Block" about={name} onPress={() => act(() => blockAction(username), `You blocked ${name}.`)} />
        </details>
    );
}

/** A list of people on an account page. After an action the row goes away, so focus moves to the heading. */
export function PeopleSection({ kind, title, description, empty, members, isPrivate = false, children }: PeopleSectionProps) {
    const heading = useRef<HTMLHeadingElement>(null);
    const [message, setMessage] = useState('');
    const headingId = `${kind}-heading`;

    const act = async (action: () => Promise<MemberActionResult>, done: string) => {
        const result = await action();

        if (result.ok) {
            setMessage(done);
            heading.current?.focus();
        }

        return result;
    };

    return (
        <section id={kind} aria-labelledby={headingId} className="panel people-section">
            <h2 ref={heading} id={headingId} tabIndex={-1} className="heading-sm">
                {title}
            </h2>
            {description ? <p className="reading">{description}</p> : null}
            <FormMessage status="success" message={message} />
            {members.length > 0 ? (
                <ul className="member-rows">
                    {members.map((member) => (
                        <MemberRow key={member.username} member={member} hasLink={kind !== 'blocked'}>
                            <RowActions kind={kind} member={member} isPrivate={isPrivate} act={act} />
                        </MemberRow>
                    ))}
                </ul>
            ) : (
                <p className="reading">{empty}</p>
            )}
            {children}
        </section>
    );
}

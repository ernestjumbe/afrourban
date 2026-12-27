'use client';

import { useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { useRouter } from 'next/navigation';

import { followAction, unfollowAction } from '@/app/members/actions';
import { FormMessage } from '@/components/account/form-message';
import type { MemberActionResult } from '@/lib/members/action-result';
import type { FollowState, MemberSummary } from '@/lib/members/schemas';

type FollowButtonProps = {
    member: Pick<MemberSummary, 'username' | 'name' | 'is_private' | 'follow_state'>;
    /** Runs the action. Game pages pass their queue here, so that only one request is open at a time. */
    send?: (action: () => Promise<MemberActionResult>) => Promise<MemberActionResult>;
    /** Gold, on the member's own page. In lists there are many, so they are plain. */
    isMain?: boolean;
    /** Says `Follow back` where a public member follows the viewer. */
    isBack?: boolean;
    /** Load the page again afterwards, because what it shows depends on the follow. */
    refreshes?: boolean;
    /** Where the question goes when there is no room for it under the button. */
    askIn?: HTMLElement | null;
};

const RESULTS: Record<FollowState, (name: string) => string> = {
    following: (name) => `You follow ${name}.`,
    requested: (name) => `You have asked to follow ${name}.`,
    none: (name) => `You do not follow ${name}.`,
    self: () => '',
};

/** What the button says, and what a screen reader adds to it. */
function words(state: FollowState, isPrivate: boolean, isBack: boolean, name: string): [string, string] {
    if (state === 'following') {
        return ['Following', ` ${name}. Stop following`];
    }

    if (state === 'requested') {
        return ['Requested', `. Withdraw your request to follow ${name}`];
    }

    return [isPrivate ? 'Ask to follow' : isBack ? 'Follow back' : 'Follow', ` ${name}`];
}

/**
 * Follow, ask, withdraw or stop following. Stopping asks first: the button only
 * says `Following`, so a tap may be a mistake. `You` for oneself, nothing for staff.
 */
export function FollowButton({ member, send = (action) => action(), isMain = false, isBack = false, refreshes = false, askIn }: FollowButtonProps) {
    const router = useRouter();
    const button = useRef<HTMLButtonElement>(null);
    const [state, setState] = useState(member.follow_state);
    const [known, setKnown] = useState(member.follow_state);
    const [isPending, setIsPending] = useState(false);
    const [isAsking, setIsAsking] = useState(false);
    const [result, setResult] = useState('');
    const [error, setError] = useState('');

    // The page was loaded again and knows better.
    if (known !== member.follow_state) {
        setKnown(member.follow_state);
        setState(member.follow_state);
    }

    if (state === null) {
        return null;
    }

    if (state === 'self') {
        return <span className="member-row__note">You</span>;
    }

    const change = async () => {
        if (isPending) {
            return;
        }

        setIsPending(true);
        setIsAsking(false);
        setError('');
        button.current?.focus();

        const { username } = member;
        const answer = await send(() => (state === 'none' ? followAction(username) : unfollowAction(username)));

        setIsPending(false);

        if (!answer.ok) {
            setError(answer.message);
        } else if (answer.followState) {
            setState(answer.followState);
            setResult(RESULTS[answer.followState](member.name));

            if (refreshes) {
                router.refresh();
            }
        }
    };

    const isFollowing = state === 'following';
    const [label, more] = words(state, member.is_private, isBack, member.name);

    const question = (
        <div className="follow__ask">
            <p className="reading">
                {member.is_private
                    ? 'This profile is private. To follow again, you will need to ask again.'
                    : 'You can follow again at any time. They are not told.'}
            </p>
            <button type="button" onClick={() => void change()} className="btn btn-danger">
                Stop following
            </button>
        </div>
    );

    return (
        <div className="follow">
            <button
                ref={button}
                type="button"
                onClick={() => (isFollowing ? setIsAsking(!isAsking) : void change())}
                aria-disabled={isPending}
                aria-expanded={isFollowing ? isAsking : undefined}
                className={isMain && state === 'none' ? 'btn' : 'btn btn-line'}
            >
                <span>
                    {label}
                    <span className="sr-only">{more}</span>
                </span>
            </button>
            {isAsking && askIn ? createPortal(question, askIn) : isAsking ? question : null}
            <span role="status" className="sr-only">
                {result}
            </span>
            <FormMessage status="error" message={error} />
        </div>
    );
}

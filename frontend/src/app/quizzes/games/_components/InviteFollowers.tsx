'use client';

import { useEffect, useRef, useState, type FormEvent } from 'react';

import { FormMessage } from '@/components/account/form-message';
import { MemberRow } from '@/components/members/MemberRow';

import type { LoadInTurn } from '../_lib/action-result';
import type { Invitee, InviteState } from '../_lib/invitees';
import { inviteFollowerAction, loadInviteesAction } from '../actions';
import { ActionButton } from './ActionButton';

const STATE_TEXTS: Record<Exclude<InviteState, 'can_invite'>, string> = { invited: 'Invited', in_game: 'In the game' };

type InviteProps = { person: Invitee; onInvite: () => ReturnType<typeof inviteFollowerAction> };

/** The button, or what has become of it. The words take the focus from the button they replace. */
function Invite({ person, onInvite }: InviteProps) {
    const { invite_state: state, name } = person;
    const words = useRef<HTMLSpanElement>(null);
    const [wasPressed, setWasPressed] = useState(false);

    useEffect(() => {
        if (wasPressed && state !== 'can_invite') {
            words.current?.focus();
        }
    }, [wasPressed, state]);

    if (state !== 'can_invite') {
        return (
            <span ref={words} tabIndex={-1} className="member-row__note">
                {STATE_TEXTS[state]}
                <span className="sr-only"> {name}</span>
            </span>
        );
    }

    return (
        <ActionButton
            label="Invite"
            about={name}
            className="btn btn-line"
            onPress={() => {
                setWasPressed(true);

                return onInvite();
            }}
        />
    );
}

type Followers = { search: string; page: number; people: Invitee[]; hasMore: boolean };

/**
 * The host's followers, to invite from the lobby. Nothing is asked for until it
 * is opened, and the search only when it is sent: requests wait for each other.
 */
export function InviteFollowers({ code, load }: { code: string; load: LoadInTurn }) {
    const list = useRef<HTMLUListElement>(null);
    const [followers, setFollowers] = useState<Followers | null>(null);
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState('');

    const show = async (search: string, page: number) => {
        setIsLoading(true);
        setError('');

        const answer = await load(() => loadInviteesAction(code, search, page));

        setIsLoading(false);

        if (!answer.ok) {
            setError(answer.message);

            return;
        }

        setFollowers((current) => {
            const before = page > 1 && current ? current.people : [];
            const known = new Set(before.map(({ username }) => username));

            // A new follower moves the others down a page.
            return { search, page, hasMore: answer.hasMore, people: [...before, ...answer.people.filter(({ username }) => !known.has(username))] };
        });

        if (page > 1) {
            list.current?.focus();
        }
    };

    const invite = async (username: string) => {
        const answer = await load(() => inviteFollowerAction(code, username));

        if (answer.ok) {
            setFollowers(
                (current) =>
                    current && {
                        ...current,
                        people: current.people.map((person) => (person.username === username ? { ...person, invite_state: answer.state } : person)),
                    },
            );
        }

        return answer;
    };

    const search = (event: FormEvent<HTMLFormElement>) => {
        event.preventDefault();
        void show(String(new FormData(event.currentTarget).get('search') ?? '').trim(), 1);
    };

    const hasNobody = followers !== null && followers.people.length === 0;
    const hasNoFollowers = hasNobody && !followers.search;

    return (
        <details
            className="start-again invite-followers"
            onToggle={(event) => {
                if (event.currentTarget.open) {
                    void show(followers?.search ?? '', 1);
                }
            }}
        >
            <summary className="btn btn-line">Invite followers</summary>
            <div className="invite-followers__panel">
                {hasNoFollowers ? (
                    <p className="reading">Nobody follows you yet, so there is nobody to invite here. Send the link or the code instead.</p>
                ) : (
                    <>
                        <p className="reading">
                            You can invite people who follow you. They see your invite on AfroUrban. Send the link too if they are not here now.
                        </p>
                        <form role="search" aria-label="Your followers" onSubmit={search} className="list-filters">
                            <label>
                                <span>Name or username</span>
                                <input name="search" type="search" maxLength={100} autoComplete="off" />
                            </label>
                            <button type="submit" className="btn btn-line">
                                Search
                            </button>
                        </form>
                    </>
                )}
                <p role="status" className="reading">
                    {isLoading ? 'Loading your followers…' : hasNobody && followers.search ? `No follower matches “${followers.search}”.` : ''}
                </p>
                <FormMessage status="error" message={error} />
                {followers && !hasNobody ? (
                    <ul ref={list} tabIndex={-1} aria-label="Followers" className="member-rows">
                        {followers.people.map((person) => (
                            // No link: leaving the page in the middle of a lobby is rarely what they want.
                            <MemberRow key={person.username} member={person} hasLink={false}>
                                <Invite person={person} onInvite={() => invite(person.username)} />
                            </MemberRow>
                        ))}
                    </ul>
                ) : null}
                {followers?.hasMore ? (
                    <button type="button" aria-disabled={isLoading} onClick={() => !isLoading && void show(followers.search, followers.page + 1)} className="btn btn-line">
                        Show more
                    </button>
                ) : null}
            </div>
        </details>
    );
}

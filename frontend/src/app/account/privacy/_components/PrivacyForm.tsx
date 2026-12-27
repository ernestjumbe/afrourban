'use client';

import { startTransition, useActionState, useState, type FormEvent } from 'react';
import Link from 'next/link';

import { FormMessage } from '@/components/account';
import { initialFormState } from '@/lib/forms/form-state';
import type { PartSetting, Privacy } from '@/lib/members/schemas';

import { PARTS } from '../_lib/settings';
import { updatePrivacy } from '../actions';

type PrivacyFormProps = {
    privacy: Privacy;
    /** False when the profile is private because there is no date of birth yet. */
    hasDateOfBirth: boolean;
};

/** What saving will do to the people who follow or have asked, said before it happens. */
function ChangeNote({ privacy, isPrivate }: { privacy: Privacy; isPrivate: boolean }) {
    const { is_private: wasPrivate, follower_count: followers, request_count: requests } = privacy;

    if (isPrivate && !wasPrivate && followers > 0) {
        return (
            <>
                {followers === 1 ? 'Your 1 follower stays' : `Your ${followers} followers stay`} and will still see your profile.{' '}
                <Link href="/account/followers#followers" className="text-link">
                    Review your followers
                </Link>
            </>
        );
    }

    if (!isPrivate && wasPrivate && requests > 0) {
        return <>{requests === 1 ? '1 waiting request' : `${requests} waiting requests`} to follow you will be accepted when you save.</>;
    }

    return null;
}

/** All five settings, saved together (FR-43). */
export function PrivacyForm({ privacy, hasDateOfBirth }: PrivacyFormProps) {
    const [state, save, isPending] = useActionState(updatePrivacy, initialFormState);
    const [isPrivate, setIsPrivate] = useState(privacy.is_private);
    const [parts, setParts] = useState<Record<PartSetting, boolean>>(privacy);

    // Not `action={save}`: React then resets the form, which clears boxes that are still on.
    const submit = (event: FormEvent<HTMLFormElement>) => {
        event.preventDefault();

        if (!isPending) {
            const data = new FormData(event.currentTarget);
            startTransition(() => save(data));
        }
    };

    return (
        <form onSubmit={submit} className="privacy-form">
            <FormMessage status={state.status} message={state.message} />
            {privacy.is_locked ? <input type="hidden" name="is_locked" value="on" /> : null}
            <div className="privacy-form__group">
                <label className="choice-line">
                    <input
                        type="checkbox"
                        name="is_private"
                        checked={isPrivate}
                        disabled={privacy.is_locked}
                        onChange={(event) => setIsPrivate(event.target.checked)}
                        aria-describedby="is-private-hint"
                    />
                    Private profile
                </label>
                <p id="is-private-hint" className="reading">
                    {privacy.is_locked ? (
                        hasDateOfBirth ? (
                            'Profiles are private until you are 18.'
                        ) : (
                            <>
                                Your profile is private until we know your age.{' '}
                                <Link href="/account/profile" className="text-link">
                                    Add your date of birth
                                </Link>
                            </>
                        )
                    ) : (
                        'When this is on, people have to ask before they can follow you. Everyone signed in can still find your name, username and picture.'
                    )}
                </p>
                <p role="status" className="reading privacy-form__note">
                    <ChangeNote privacy={privacy} isPrivate={isPrivate} />
                </p>
            </div>
            <fieldset className="privacy-form__group">
                <legend className="heading-sm">Show on your profile</legend>
                <p className="reading">
                    {isPrivate ? 'Only followers you have accepted see what you turn on.' : 'Everyone signed in sees what you turn on.'}
                </p>
                {PARTS.map(({ name, label }) => (
                    <label key={name} className="choice-line">
                        <input
                            type="checkbox"
                            name={name}
                            checked={parts[name]}
                            onChange={(event) => setParts({ ...parts, [name]: event.target.checked })}
                        />
                        {label}
                    </label>
                ))}
            </fieldset>
            <p className="reading">
                {isPrivate
                    ? 'You are left out of other people’s lists, except for their owner and your followers.'
                    : 'You can still appear in other people’s lists of who they follow, even when your own lists are off.'}
            </p>
            <div>
                <button type="submit" aria-disabled={isPending} className="btn">
                    {isPending ? 'Saving…' : 'Save privacy'}
                </button>
            </div>
        </form>
    );
}

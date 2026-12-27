'use client';

import { useState, type FormEvent } from 'react';
import { useRouter } from 'next/navigation';

import { blockAction, reportAction } from '@/app/members/actions';
import { ActionButton } from '@/app/quizzes/games/_components/ActionButton';
import { FormMessage } from '@/components/account/form-message';
import { IdentityHeader } from '@/components/account/identity-header';
import { FollowButton } from '@/components/members/FollowButton';
import { BLOCK_TEXT } from '@/components/members/PeopleSection';
import type { MemberProfile } from '@/lib/members/schemas';

import { REPORT_NOTE_MAX, REPORT_REASONS } from '../../_lib/report';

function ReportForm({ username }: { username: string }) {
    const [isPending, setIsPending] = useState(false);
    const [isDone, setIsDone] = useState(false);
    const [error, setError] = useState('');

    const send = async (event: FormEvent<HTMLFormElement>) => {
        event.preventDefault();

        if (isPending) {
            return;
        }

        const data = new FormData(event.currentTarget);

        setIsPending(true);
        setError('');

        const result = await reportAction(username, { reason: String(data.get('reason') ?? ''), note: String(data.get('note') ?? '') });

        setIsPending(false);

        if (result.ok) {
            setIsDone(true);
        } else {
            setError(result.message);
        }
    };

    if (isDone) {
        return <FormMessage status="success" message="Thank you. We will look at this profile." />;
    }

    return (
        <form onSubmit={(event) => void send(event)} className="profile-report">
            <fieldset>
                <legend className="registration-field__label">What is wrong?</legend>
                {REPORT_REASONS.map(({ value, label }) => (
                    <label key={value} className="choice-line">
                        <input type="radio" name="reason" value={value} required />
                        {label}
                    </label>
                ))}
            </fieldset>
            <div className="registration-field">
                <label htmlFor="report-note" className="registration-field__label">
                    Anything to add?
                </label>
                <div className="registration-input-shell items-stretch">
                    <textarea
                        id="report-note"
                        name="note"
                        rows={3}
                        maxLength={REPORT_NOTE_MAX}
                        aria-describedby="report-note-hint"
                        className="registration-input min-h-[6rem] resize-y"
                    />
                </div>
                <p id="report-note-hint" className="registration-field__hint">
                    You can leave this empty. Up to {REPORT_NOTE_MAX} characters.
                </p>
            </div>
            <button type="submit" aria-disabled={isPending} className="btn btn-danger">
                {isPending ? 'One moment…' : 'Report'}
            </button>
            <FormMessage status="error" message={error} />
        </form>
    );
}

type ProfileHeaderProps = {
    member: Pick<MemberProfile, 'username' | 'name' | 'avatar' | 'is_private' | 'follow_state'>;
    caption: string;
};

/**
 * The top of someone else's page: who they are, the follow button, and `More`
 * with blocking and reporting. Its panel opens below, so no button moves.
 */
export function ProfileHeader({ member, caption }: ProfileHeaderProps) {
    const { username, name } = member;
    const router = useRouter();
    const [isOpen, setIsOpen] = useState(false);
    const [question, setQuestion] = useState<HTMLDivElement | null>(null);

    const block = async () => {
        const result = await blockAction(username);

        if (result.ok) {
            // This page is now a 404. The privacy page is where they can undo it.
            router.push('/account/privacy#blocked');
        }

        return result;
    };

    return (
        <>
            <IdentityHeader title={name} headingLevel="h1" caption={caption} imageUrl={member.avatar}>
                <FollowButton member={member} isMain refreshes askIn={question} />
                <button
                    type="button"
                    aria-expanded={isOpen}
                    aria-controls={isOpen ? 'profile-more' : undefined}
                    onClick={() => setIsOpen(!isOpen)}
                    className="btn btn-line"
                >
                    <span>
                        {isOpen ? 'Close' : 'More'}
                        <span className="sr-only"> about {name}</span>
                    </span>
                </button>
            </IdentityHeader>
            <div ref={setQuestion} className="profile-question" />
            {isOpen ? (
                <div id="profile-more" className="profile-more__panel">
                    {/* Staff have no profile, so they cannot block. */}
                    {member.follow_state !== null ? (
                        <section className="profile-more__part">
                            <h2 className="heading-sm">Block</h2>
                            <p className="reading">{BLOCK_TEXT}</p>
                            <ActionButton label="Block" about={name} onPress={block} />
                        </section>
                    ) : null}
                    <section className="profile-more__part">
                        <h2 className="heading-sm">Report</h2>
                        <p className="reading">A report goes to our staff. The member is not told.</p>
                        <ReportForm username={username} />
                    </section>
                </div>
            ) : null}
        </>
    );
}

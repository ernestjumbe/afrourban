'use client';

import { useState, useSyncExternalStore } from 'react';

import { gamePath } from '../_lib/game-code';

const never = () => () => undefined;

type InviteLinksProps = {
    code: string;
    quizTitle: string;
};

/** Ways to send the game's link. Sharing only shows where the browser can do it. */
export function InviteLinks({ code, quizTitle }: InviteLinksProps) {
    const canShare = useSyncExternalStore(
        never,
        () => typeof navigator.share === 'function',
        () => false,
    );
    const [message, setMessage] = useState('');

    const link = () => `${window.location.origin}${gamePath(code)}`;

    const copy = async () => {
        try {
            await navigator.clipboard.writeText(link());
            setMessage('Link copied.');
        } catch {
            setMessage(`Your browser did not let us copy. The link is ${link()}`);
        }
    };

    const share = async () => {
        try {
            await navigator.share({ title: 'Join my quiz', text: `Play “${quizTitle}” with me on AfroUrban.`, url: link() });
        } catch {
            // Closing the share sheet ends here too, and is not an error.
        }
    };

    return (
        <div className="game-invite">
            <div className="empty-page__actions">
                <button type="button" onClick={() => void copy()} className="btn btn-line">
                    Copy link
                </button>
                {canShare ? (
                    <button type="button" onClick={() => void share()} className="btn btn-line">
                        Share link
                    </button>
                ) : null}
            </div>
            <p role="status" className="reading">
                {message}
            </p>
        </div>
    );
}

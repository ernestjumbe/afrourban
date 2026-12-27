'use client';

import { useRef, useState } from 'react';
import { Bookmark } from 'lucide-react';
import { useRouter } from 'next/navigation';

import { FormMessage } from '@/components/account/form-message';

import { bookmarkAction, removeBookmarkAction } from '../actions';

type BookmarkButtonProps = {
    event: { id: number; title: string; isBookmarked: boolean };
    /**
     * Load the page again afterwards, so that coming back to it shows the right state.
     * Leave it off in a list of bookmarks: the row would go away and could not be undone.
     */
    refreshes?: boolean;
    /** In a list where everything is bookmarked: the button says what it does, "Remove" and then "Undo". */
    inList?: boolean;
    className?: string;
};

/** What the button shows, and what only screen readers hear after it. */
function words(title: string, isBookmarked: boolean, inList: boolean): [string, string] {
    if (inList) {
        return isBookmarked ? ['Remove', ` ${title} from your saved events`] : ['Undo', ` removing ${title}`];
    }

    return isBookmarked ? ['Bookmarked', ` ${title}. Remove bookmark`] : ['Bookmark', ` ${title}`];
}

/** Bookmark an event, or remove the bookmark. It asks no question, because a second press undoes it. */
export function BookmarkButton({ event, refreshes = false, inList = false, className = 'btn btn-line' }: BookmarkButtonProps) {
    const router = useRouter();
    const button = useRef<HTMLButtonElement>(null);
    const [isBookmarked, setIsBookmarked] = useState(event.isBookmarked);
    const [known, setKnown] = useState(event.isBookmarked);
    const [isPending, setIsPending] = useState(false);
    const [result, setResult] = useState('');
    const [error, setError] = useState('');

    // The page was loaded again and knows better.
    if (known !== event.isBookmarked) {
        setKnown(event.isBookmarked);
        setIsBookmarked(event.isBookmarked);
    }

    const change = async () => {
        if (isPending) {
            return;
        }

        setIsPending(true);
        setError('');
        // Safari does not focus a button that is clicked.
        button.current?.focus();

        const answer = await (isBookmarked ? removeBookmarkAction(event.id) : bookmarkAction(event.id));

        setIsPending(false);

        if (!answer.ok) {
            setError(answer.message);

            return;
        }

        setIsBookmarked(answer.isBookmarked);
        setResult(answer.isBookmarked ? `You bookmarked ${event.title}.` : `You removed the bookmark from ${event.title}.`);

        if (refreshes) {
            router.refresh();
        }
    };

    const [label, more] = words(event.title, isBookmarked, inList);

    return (
        <div className="bookmark">
            <button ref={button} type="button" onClick={() => void change()} aria-disabled={isPending} className={className}>
                {/* An outline, and filled in once it is bookmarked. The words say it too. */}
                <Bookmark size={20} aria-hidden="true" fill={isBookmarked ? 'currentColor' : 'none'} className="shrink-0" />
                <span>
                    {label}
                    <span className="sr-only">{more}</span>
                </span>
            </button>
            {inList && !isBookmarked ? <span className="bookmark__note">Removed</span> : null}
            <span role="status" className="sr-only">
                {result}
            </span>
            <FormMessage status="error" message={error} />
        </div>
    );
}

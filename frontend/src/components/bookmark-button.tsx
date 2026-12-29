'use client';

import { useRef, useState } from 'react';
import { Bookmark } from 'lucide-react';
import { useRouter } from 'next/navigation';

import { FormMessage } from '@/components/account/form-message';
import type { BookmarkActionResult } from '@/lib/bookmarks';

export type BookmarkToggleProps = {
    /** Of the event or quiz. Screen readers hear it after the label. */
    title: string;
    isBookmarked: boolean;
    /** The list it is removed from, such as `saved quizzes`. */
    listName: string;
    onAdd: () => Promise<BookmarkActionResult>;
    onRemove: () => Promise<BookmarkActionResult>;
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
function words(title: string, isBookmarked: boolean, listName: string, inList: boolean): [string, string] {
    if (inList) {
        return isBookmarked ? ['Remove', ` ${title} from your ${listName}`] : ['Undo', ` removing ${title}`];
    }

    return isBookmarked ? ['Bookmarked', ` ${title}. Remove bookmark`] : ['Bookmark', ` ${title}`];
}

/**
 * Bookmark something, or remove the bookmark. It asks no question, because a second press
 * undoes it. Pages use the button of their feature, which knows the actions.
 */
export function BookmarkToggle({
    title,
    isBookmarked: given,
    listName,
    onAdd,
    onRemove,
    refreshes = false,
    inList = false,
    className = 'btn btn-line',
}: BookmarkToggleProps) {
    const router = useRouter();
    const button = useRef<HTMLButtonElement>(null);
    const [isBookmarked, setIsBookmarked] = useState(given);
    const [known, setKnown] = useState(given);
    const [isPending, setIsPending] = useState(false);
    const [result, setResult] = useState('');
    const [error, setError] = useState('');

    // The page was loaded again and knows better.
    if (known !== given) {
        setKnown(given);
        setIsBookmarked(given);
    }

    const change = async () => {
        if (isPending) {
            return;
        }

        setIsPending(true);
        setError('');
        // Safari does not focus a button that is clicked.
        button.current?.focus();

        const answer = await (isBookmarked ? onRemove() : onAdd());

        setIsPending(false);

        if (!answer.ok) {
            setError(answer.message);

            return;
        }

        setIsBookmarked(answer.isBookmarked);
        setResult(answer.isBookmarked ? `You bookmarked ${title}.` : `You removed the bookmark from ${title}.`);

        if (refreshes) {
            router.refresh();
        }
    };

    const [label, more] = words(title, isBookmarked, listName, inList);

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

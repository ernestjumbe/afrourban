'use client';

import { BookmarkToggle, type BookmarkToggleProps } from '@/components/bookmark-button';

import { bookmarkAction, removeBookmarkAction } from '../actions';

type BookmarkButtonProps = Pick<BookmarkToggleProps, 'refreshes' | 'inList' | 'className'> & {
    event: { id: number; title: string; isBookmarked: boolean };
};

/** Bookmark an event, or remove the bookmark. */
export function BookmarkButton({ event, ...options }: BookmarkButtonProps) {
    return (
        <BookmarkToggle
            {...options}
            title={event.title}
            isBookmarked={event.isBookmarked}
            listName="saved events"
            onAdd={() => bookmarkAction(event.id)}
            onRemove={() => removeBookmarkAction(event.id)}
        />
    );
}

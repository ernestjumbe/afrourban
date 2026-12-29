'use client';

import { BookmarkToggle, type BookmarkToggleProps } from '@/components/bookmark-button';

import { bookmarkQuizAction, removeQuizBookmarkAction } from '../actions';

type QuizBookmarkButtonProps = Pick<BookmarkToggleProps, 'refreshes' | 'inList' | 'className'> & {
    quiz: { id: number; title: string; isBookmarked: boolean };
};

/** Bookmark a quiz, or remove the bookmark. */
export function QuizBookmarkButton({ quiz, ...options }: QuizBookmarkButtonProps) {
    return (
        <BookmarkToggle
            {...options}
            title={quiz.title}
            isBookmarked={quiz.isBookmarked}
            listName="saved quizzes"
            onAdd={() => bookmarkQuizAction(quiz.id)}
            onRemove={() => removeQuizBookmarkAction(quiz.id)}
        />
    );
}

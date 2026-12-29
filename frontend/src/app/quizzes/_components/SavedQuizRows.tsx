import type { ReactNode } from 'react';
import Link from 'next/link';

import { displayFontClass } from '@/lib/display-font';
import { quizTopic } from '@/lib/topics';

import { quizFacts, quizProgress, type Quiz } from '../_lib/schemas';

type SavedQuizRowsProps = {
    quizzes: Quiz[];
    /** Draws a button in each row. The rest of the row still opens the quiz. */
    renderAction?: (quiz: Quiz) => ReactNode;
};

/** The viewer's own saved quizzes, one quiet row each, with how they have done. The mark at the start is the topic colour. */
export function SavedQuizRows({ quizzes, renderAction }: SavedQuizRowsProps) {
    return (
        <ul className="rows">
            {quizzes.map((quiz) => (
                <li key={quiz.id} className={`row ${quizTopic(quiz.tags)}`}>
                    <span aria-hidden="true" className="row__mark" />
                    <Link href={`/quizzes/${quiz.id}`} className={`row__title block-link ${displayFontClass(quiz.title)}`}>
                        {quiz.title}
                    </Link>
                    <span className="row__note">{[quizFacts(quiz), quizProgress(quiz)].filter(Boolean).join('. ')}</span>
                    {renderAction ? <div className="row__action">{renderAction(quiz)}</div> : null}
                </li>
            ))}
        </ul>
    );
}

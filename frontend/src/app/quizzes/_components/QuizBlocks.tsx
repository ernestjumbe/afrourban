import type { CSSProperties } from 'react';
import Link from 'next/link';

import { displayFontClass } from '@/lib/display-font';
import { quizPattern, quizTopic, TOPICS } from '@/lib/topics';

import { quizLength, type QuizLength } from '../_lib/filters';
import { quizFacts, quizProgress, type Quiz } from '../_lib/schemas';

const ROW_PARTS = 12;

/** Parts of a twelve-part row: a quarter, a third or half. Under three there is no room for a title. */
const LENGTH_PARTS: Record<QuizLength, number> = { short: 3, medium: 4, long: 6 };

const blockSize = (questions: number) => LENGTH_PARTS[quizLength(questions)];

/**
 * Put quizzes in the order they are drawn, so Tab and screen readers follow the
 * page. Each quiz goes in the first row with room for it, which keeps the cloth
 * full; the grid itself never moves a block out of order.
 */
export function weaveQuizzes(quizzes: Quiz[]): Quiz[] {
    const rows: { room: number; quizzes: Quiz[] }[] = [];

    for (const quiz of quizzes) {
        const size = blockSize(quiz.question_count);
        let row = rows.find(({ room }) => room >= size);

        if (!row) {
            row = { room: ROW_PARTS, quizzes: [] };
            rows.push(row);
        }

        row.room -= size;
        row.quizzes.push(quiz);
    }

    return rows.flatMap((row) => row.quizzes);
}

type QuizBlocksProps = {
    quizzes: Quiz[];
    /** Heading beside the colour key, when the page has more than this list. */
    title?: string;
    /** Codes of the places that the list is narrowed to. A quiz about many places names one of these. */
    chosenPlaces?: string[];
};

/**
 * Quizzes woven into rows. Width is the length of the quiz: short, medium or long.
 * On a phone the cloth turns and height is.
 */
export function QuizBlocks({ quizzes, title, chosenPlaces }: QuizBlocksProps) {
    const BlockHeading = title ? 'h3' : 'h2';

    return (
        <div className="quiz-list">
            <div className="cloth-head">
                {title ? <h2 className="heading-sm">{title}</h2> : null}
                <ul aria-label="What the colours mean" className="cloth-key">
                    {TOPICS.map((topic) => (
                        <li key={topic.className} className={topic.className}>
                            <span aria-hidden="true" className="cloth-key__swatch" />
                            {topic.name}
                        </li>
                    ))}
                </ul>
            </div>
            <ul aria-label="Quizzes" className="cloth threads bleed">
                {weaveQuizzes(quizzes).map((quiz) => {
                    const topic = quizTopic(quiz.tags);
                    const progress = quizProgress(quiz);

                    return (
                        <li
                            key={quiz.id}
                            className={`cloth-block ${topic}`}
                            style={{ '--size': blockSize(quiz.question_count) } as CSSProperties}
                        >
                            <span aria-hidden="true" className={`cloth-block__band ${quizPattern(topic)}`} />
                            <div className="cloth-block__body">
                                <BlockHeading className={`cloth-block__title ${displayFontClass(quiz.title)}`}>
                                    <Link href={`/quizzes/${quiz.id}`} className="block-link">
                                        {quiz.title}
                                    </Link>
                                </BlockHeading>
                                <div className="cloth-block__meta">
                                    {progress ? <p className="cloth-block__progress">{progress}</p> : null}
                                    <p>{quizFacts(quiz, chosenPlaces)}</p>
                                </div>
                            </div>
                        </li>
                    );
                })}
            </ul>
        </div>
    );
}

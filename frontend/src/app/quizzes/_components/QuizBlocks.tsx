import type { CSSProperties } from 'react';
import Link from 'next/link';

import { displayFontClass } from '@/lib/display-font';
import { quizPattern, quizTopic, TOPICS } from '@/lib/topics';

import { quizFacts, type Quiz } from '../_lib/schemas';

/** Parts of a twelve-part row. Under three there is no room for a title. */
const blockSize = (questions: number) => Math.min(Math.max(questions, 3), 12);

/**
 * Quizzes woven into rows. Width is the number of questions; on a phone the
 * cloth turns and height is.
 */
export function QuizBlocks({ quizzes }: { quizzes: Quiz[] }) {
    return (
        <div className="quiz-list">
            <ul aria-label="What the colours mean" className="cloth-key">
                {TOPICS.map((topic) => (
                    <li key={topic.className} className={topic.className}>
                        <span aria-hidden="true" className="cloth-key__swatch" />
                        {topic.name}
                    </li>
                ))}
            </ul>
            <ul aria-label="Quizzes" className="cloth threads bleed">
                {quizzes.map((quiz) => {
                    const topic = quizTopic(quiz.tags.map((tag) => tag.name));

                    return (
                        <li
                            key={quiz.id}
                            className={`cloth-block ${topic}`}
                            style={{ '--size': blockSize(quiz.question_count) } as CSSProperties}
                        >
                            <span aria-hidden="true" className={`cloth-block__band ${quizPattern(topic)}`} />
                            <div className="cloth-block__body">
                                <h2 className={`cloth-block__title ${displayFontClass(quiz.title)}`}>
                                    <Link href={`/quizzes/${quiz.id}`} className="block-link">
                                        {quiz.title}
                                    </Link>
                                </h2>
                                <p className="cloth-block__meta">{quizFacts(quiz)}</p>
                            </div>
                        </li>
                    );
                })}
            </ul>
        </div>
    );
}

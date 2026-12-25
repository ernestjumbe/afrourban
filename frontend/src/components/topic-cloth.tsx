import type { CSSProperties } from 'react';

export type Topic = {
    name: string;
    text: string;
    /** Sets the colour. Each topic keeps the same one everywhere on the site. */
    className: 'topic-music' | 'topic-food' | 'topic-style' | 'topic-history';
    /** Share of the row, so the seams do not line up. */
    span: number;
};

/** The four topics as woven blocks, plain because pattern is kept for quizzes. */
export function TopicCloth({ topics }: { topics: Topic[] }) {
    return (
        <ul className="topic-cloth bleed" aria-label="Topics">
            {topics.map((topic) => (
                <li key={topic.name} className={`topic-cloth__block ${topic.className}`} style={{ '--span': topic.span } as CSSProperties}>
                    <h2 className="topic-cloth__name">{topic.name}</h2>
                    <p className="topic-cloth__text">{topic.text}</p>
                </li>
            ))}
        </ul>
    );
}

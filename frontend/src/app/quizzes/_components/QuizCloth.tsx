import type { CSSProperties } from 'react';

import type { PatternClass, TopicClass } from '@/lib/topics';

/** `answered` is a strip whose result is not known yet; `open` is still to come. */
export type Strip = 'right' | 'missed' | 'answered' | 'open';

/** How each patterned strip is woven. `null` is a plain piece. Strips take turns. */
const WEAVES: readonly (PatternClass | null)[][] = [
    ['pattern-diamond', null, 'pattern-weft', null, 'pattern-diamond'],
    [null, 'pattern-check', null, 'pattern-weft', null],
    ['pattern-bars', null, 'pattern-check', null, 'pattern-bars'],
    [null, 'pattern-diamond', null, 'pattern-bars', null],
    ['pattern-weft', null, 'pattern-diamond', null, 'pattern-check'],
];

/** The cloth a player weaves: one strip for each question, in the quiz's topic colours. */
export function QuizCloth({ strips, topic, label }: { strips: Strip[]; topic: TopicClass; label: string }) {
    return (
        <div role="img" aria-label={label} className={`quiz-cloth ${topic}`} style={{ '--strips': strips.length } as CSSProperties}>
            {strips.map((strip, index) => (
                <div key={index} data-strip={strip} className={`quiz-strip quiz-strip--${strip} ${strip === 'open' ? 'threads' : ''}`}>
                    {strip === 'right'
                        ? WEAVES[index % WEAVES.length]?.map((pattern, piece) => <span key={piece} className={pattern ?? ''} />)
                        : null}
                </div>
            ))}
        </div>
    );
}

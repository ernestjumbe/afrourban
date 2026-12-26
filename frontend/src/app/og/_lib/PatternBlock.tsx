import type { PatternClass, TopicClass } from '@/lib/topics';

import { PATTERN_TILES, TOPIC_COLOURS } from './palette';

const TILE = 48;

type PatternBlockProps = {
    topic: TopicClass;
    pattern: PatternClass;
    width: number;
    height: number;
    /** 1 is the size on the site's own pages. */
    scale?: number;
};

/** A woven piece in a topic's two colours. */
export function PatternBlock({ topic, pattern, width, height, scale = 1 }: PatternBlockProps) {
    const { topic: base, alt } = TOPIC_COLOURS[topic];
    const size = TILE * scale;
    const tiles = [];

    for (let y = 0; y < height; y += size) {
        for (let x = 0; x < width; x += size) {
            tiles.push(<path key={`${x}-${y}`} d={PATTERN_TILES[pattern]} fill={alt} transform={`translate(${x} ${y}) scale(${scale})`} />);
        }
    }

    return (
        <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
            <rect width={width} height={height} fill={base} />
            {tiles}
        </svg>
    );
}

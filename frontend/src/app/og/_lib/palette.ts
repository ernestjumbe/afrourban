import type { PatternClass, TopicClass } from '@/lib/topics';

/*
 * The night theme in hex. Share images are drawn without a stylesheet, so they
 * cannot read the tokens. `tests/unit/share/palette.test.ts` fails when these
 * and `styles/tokens.css` differ.
 */
export const NIGHT = {
    ground: '#0e0e0e',
    surface: '#1c1916',
    ink: '#ffffff',
    'ink-muted': '#d6d2ca',
    thread: '#4a443b',
    action: '#d4a017',
    'on-action': '#1a1a1a',
    'topic-music': '#2c3f8f',
    'on-topic-music': '#ffffff',
    'topic-food': '#d4a017',
    'on-topic-food': '#14110b',
    'topic-style': '#a8452a',
    'on-topic-style': '#ffffff',
    'topic-history': '#1f6b52',
    'on-topic-history': '#ffffff',
} as const;

/** `--topic`, `--on-topic` and `--topic-alt` of each topic class in `styles/components.css`. */
export const TOPIC_COLOURS: Record<TopicClass, { topic: string; onTopic: string; alt: string }> = {
    'topic-music': { topic: NIGHT['topic-music'], onTopic: NIGHT['on-topic-music'], alt: NIGHT['topic-food'] },
    'topic-food': { topic: NIGHT['topic-food'], onTopic: NIGHT['on-topic-food'], alt: NIGHT['topic-style'] },
    'topic-style': { topic: NIGHT['topic-style'], onTopic: NIGHT['on-topic-style'], alt: NIGHT['topic-food'] },
    'topic-history': { topic: NIGHT['topic-history'], onTopic: NIGHT['on-topic-history'], alt: NIGHT['topic-food'] },
    'topic-none': { topic: NIGHT.surface, onTopic: NIGHT.ink, alt: NIGHT.thread },
};

/** The shapes in the second colour, on a 48 by 48 tile, as in `styles/components.css`. */
export const PATTERN_TILES: Record<PatternClass, string> = {
    'pattern-diamond': 'M24 0L48 24L24 48L0 24Z',
    'pattern-check': 'M24 0H48V24H24ZM0 24H24V48H0Z',
    'pattern-weft': 'M12 0H24V48H12ZM36 0H48V48H36Z',
    'pattern-bars': 'M0 12H48V24H0ZM0 36H48V48H0Z',
};

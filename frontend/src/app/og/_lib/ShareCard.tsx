import { needsTextFont } from '@/lib/display-font';
import { TOPICS, type PatternClass, type TopicClass } from '@/lib/topics';

import { NIGHT, PATTERN_TILES, TOPIC_COLOURS } from './palette';

export const DISPLAY_FONT = 'Familjen Grotesk';
export const TEXT_FONT = 'Source Sans 3';

export type ShareCardProps = {
    /** The logo as a data address. It must suit the background: white, or ink on gold. */
    logo: string;
    title: string;
    text: string;
    /** The call to action, drawn as the page's main button. */
    action: string;
    /** One quiz, event or business. Without it the card stands for the site and has the four topics. */
    item?: {
        topic: TopicClass;
        pattern: PatternClass;
        /** Fill the card with the topic, as a quiz or event page does. A business has only the band. */
        fill: boolean;
    };
};

/** Shares of the row, the same as the homepage's cloth. */
const TOPIC_SPANS = [7, 5, 4, 8];

const EDGE_WIDTH = 96;
const CARD_HEIGHT = 630;
const TILE = 48;

/** Titles come from people and can be 255 characters. Shorter ones are larger; the longest are cut at three lines. */
function titleSize(title: string): number {
    if (title.length <= 26) {
        return 104;
    }

    if (title.length <= 48) {
        return 84;
    }

    return title.length <= 80 ? 68 : 56;
}

function PatternEdge({ topic, pattern }: { topic: TopicClass; pattern: PatternClass }) {
    const { topic: base, alt } = TOPIC_COLOURS[topic];
    const tiles = [];

    for (let y = 0; y < CARD_HEIGHT; y += TILE) {
        for (let x = 0; x < EDGE_WIDTH; x += TILE) {
            tiles.push(<path key={`${x}-${y}`} d={PATTERN_TILES[pattern]} fill={alt} transform={`translate(${x} ${y})`} />);
        }
    }

    return (
        <svg width={EDGE_WIDTH} height={CARD_HEIGHT} viewBox={`0 0 ${EDGE_WIDTH} ${CARD_HEIGHT}`}>
            <rect width={EDGE_WIDTH} height={CARD_HEIGHT} fill={base} />
            {tiles}
        </svg>
    );
}

/**
 * The image shown with a shared link: logo, title, one line and a call to
 * action. Drawn by `next/og`, which knows only flexbox and inline styles.
 */
export function ShareCard({ logo, title, text, action, item }: ShareCardProps) {
    const filled = item?.fill ? TOPIC_COLOURS[item.topic] : null;
    const background = filled?.topic ?? NIGHT.ground;
    const button = filled ? { background: filled.onTopic, color: filled.topic } : { background: NIGHT.action, color: NIGHT['on-action'] };

    return (
        <div style={{ display: 'flex', width: '100%', height: '100%', background, color: filled?.onTopic ?? NIGHT.ink, fontFamily: TEXT_FONT }}>
            {item ? <PatternEdge topic={item.topic} pattern={item.pattern} /> : null}
            <div style={{ display: 'flex', flex: 1, flexDirection: 'column', justifyContent: 'space-between' }}>
                <div
                    style={{
                        display: 'flex',
                        flex: 1,
                        flexDirection: 'column',
                        justifyContent: 'space-between',
                        padding: item ? '48px 64px 56px 56px' : '48px 64px 40px',
                    }}
                >
                    {/* eslint-disable-next-line @next/next/no-img-element -- next/og draws plain img elements only */}
                    <img src={logo} alt="" width={204} height={56} />
                    <div style={{ display: 'flex', flexDirection: 'column' }}>
                        <div
                            style={{
                                display: 'block',
                                fontFamily: needsTextFont(title) ? TEXT_FONT : DISPLAY_FONT,
                                fontSize: titleSize(title),
                                fontWeight: 700,
                                letterSpacing: '-0.03em',
                                lineClamp: 3,
                                lineHeight: 1,
                                // Balancing a title that is cut would leave it narrow.
                                textWrap: title.length <= 80 ? 'balance' : 'wrap',
                                wordBreak: 'break-word',
                            }}
                        >
                            {title}
                        </div>
                        <div
                            style={{
                                display: 'block',
                                marginTop: 20,
                                color: filled?.onTopic ?? NIGHT['ink-muted'],
                                fontSize: 32,
                                lineClamp: 2,
                                lineHeight: 1.3,
                            }}
                        >
                            {text}
                        </div>
                    </div>
                    <div
                        style={{
                            display: 'flex',
                            alignSelf: 'flex-start',
                            padding: '20px 40px 22px',
                            fontFamily: DISPLAY_FONT,
                            fontSize: 38,
                            fontWeight: 700,
                            lineHeight: 1.1,
                            ...button,
                        }}
                    >
                        {action}
                    </div>
                </div>
                {item ? null : (
                    <div style={{ display: 'flex' }}>
                        {TOPICS.map(({ name, className }, index) => (
                            <div
                                key={name}
                                style={{
                                    display: 'flex',
                                    flexBasis: 0,
                                    flexGrow: TOPIC_SPANS[index],
                                    padding: '22px 24px 24px',
                                    background: TOPIC_COLOURS[className].topic,
                                    color: TOPIC_COLOURS[className].onTopic,
                                    fontFamily: DISPLAY_FONT,
                                    fontSize: 28,
                                    fontWeight: 700,
                                }}
                            >
                                {name}
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}

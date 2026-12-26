import { needsTextFont } from '@/lib/display-font';
import type { PatternClass, TopicClass } from '@/lib/topics';

import { TOPIC_COLOURS } from './palette';
import { PatternBlock } from './PatternBlock';
import { DISPLAY_FONT, TEXT_FONT } from './ShareCard';

export const STORY_IMAGE_SIZE = { width: 1080, height: 1920 };

/** Social apps put their own buttons over the top and bottom, so only the pattern goes there. */
const TOP = 270;
const BOTTOM = 380;

export type StoryRow = {
    place: string;
    /** Only letters the fonts have: see `storyName`. */
    name: string;
    score: string;
    /** Drawn as a filled row. */
    isWinner: boolean;
};

export type StoryCardProps = {
    logo: string;
    /** What happened, such as `Leo won our quiz`. */
    headline: string;
    /** The quiz's title. */
    title: string;
    /** Such as `Geography quiz, 5 questions, 6 players`. */
    facts: string;
    rows: StoryRow[];
    /** The quiz's own address, such as `afrourban.example/quizzes/3`. */
    address: string;
    topic: TopicClass;
    pattern: PatternClass;
};

const ONE_LINE = { display: 'block', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } as const;

/** The ranking of a multiplayer game, for social media stories. It has no code or link to the game. */
export function StoryCard({ logo, headline, title, facts, rows, address, topic, pattern }: StoryCardProps) {
    const { topic: background, onTopic } = TOPIC_COLOURS[topic];
    const { width, height } = STORY_IMAGE_SIZE;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', width, height, background, color: onTopic, fontFamily: TEXT_FONT }}>
            <PatternBlock topic={topic} pattern={pattern} width={width} height={TOP} scale={2} />
            <div
                style={{
                    display: 'flex',
                    height: height - TOP - BOTTOM,
                    flexDirection: 'column',
                    justifyContent: 'space-between',
                    padding: '48px 72px',
                }}
            >
                {/* eslint-disable-next-line @next/next/no-img-element -- next/og draws plain img elements only */}
                <img src={logo} alt="" width={262} height={72} />
                <div style={{ display: 'flex', flexDirection: 'column' }}>
                    <div
                        style={{
                            display: 'block',
                            fontFamily: needsTextFont(headline) ? TEXT_FONT : DISPLAY_FONT,
                            fontSize: headline.length <= 18 ? 112 : 84,
                            fontWeight: 700,
                            letterSpacing: '-0.03em',
                            lineClamp: 2,
                            lineHeight: 1,
                        }}
                    >
                        {headline}
                    </div>
                    {/* Quiz titles can be 255 characters. */}
                    <div
                        style={{
                            display: 'block',
                            marginTop: 24,
                            fontSize: 50,
                            fontWeight: 700,
                            lineClamp: 2,
                            lineHeight: 1.15,
                            wordBreak: 'break-word',
                        }}
                    >
                        {title}
                    </div>
                    <div style={{ ...ONE_LINE, marginTop: 4, fontSize: 40 }}>{facts}</div>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column' }}>
                    <div
                        style={{
                            display: 'flex',
                            justifyContent: 'space-between',
                            paddingBottom: 12,
                            borderBottom: `4px solid ${onTopic}`,
                            fontSize: 36,
                        }}
                    >
                        <div>Final ranking</div>
                        <div>Right answers</div>
                    </div>
                    {rows.map(({ place, name, score, isWinner }, index) => (
                        <div
                            key={index}
                            style={{
                                display: 'flex',
                                height: 86,
                                alignItems: 'center',
                                // Wider than the others, so that the words stay in line.
                                margin: isWinner ? '0 -20px' : 0,
                                padding: isWinner ? '0 20px' : 0,
                                borderBottom: `2px solid ${isWinner ? background : onTopic}`,
                                background: isWinner ? onTopic : background,
                                color: isWinner ? background : onTopic,
                                fontSize: 44,
                                fontWeight: 700,
                            }}
                        >
                            <div style={{ display: 'flex', width: 120, flexShrink: 0 }}>{place}</div>
                            <div style={{ ...ONE_LINE, flex: 1, minWidth: 0, paddingRight: 32 }}>{name}</div>
                            <div style={{ display: 'flex', flexShrink: 0 }}>{score}</div>
                        </div>
                    ))}
                </div>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                    <div
                        style={{
                            display: 'flex',
                            padding: '20px 40px 22px',
                            background: onTopic,
                            color: background,
                            fontFamily: DISPLAY_FONT,
                            fontSize: 44,
                            fontWeight: 700,
                            lineHeight: 1.1,
                        }}
                    >
                        Play this quiz
                    </div>
                    <div style={{ display: 'flex', fontSize: 40, fontWeight: 700 }}>{address}</div>
                </div>
            </div>
            <PatternBlock topic={topic} pattern={pattern} width={width} height={BOTTOM} scale={2} />
        </div>
    );
}

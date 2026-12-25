/*
 * Which topic colour an item gets. This is the only place that decides it.
 * Colour means topic, so anything that is not clearly one of the four topics
 * gets `topic-none`: the plain panel colour, never a guess.
 */

export type TopicClass = 'topic-music' | 'topic-food' | 'topic-style' | 'topic-history' | 'topic-none';

export type PatternClass = 'pattern-diamond' | 'pattern-check' | 'pattern-weft' | 'pattern-bars';

/** The four topics, in the order they are named on the site. */
export const TOPICS: readonly { name: string; className: TopicClass }[] = [
    { name: 'Music', className: 'topic-music' },
    { name: 'Food', className: 'topic-food' },
    { name: 'Art and style', className: 'topic-style' },
    { name: 'History and community', className: 'topic-history' },
];

/** `EventCategory` values. Workshops and "other" can be about anything, so they have no topic. */
const EVENT_TOPICS = new Map<string, TopicClass>([
    ['music', 'topic-music'],
    ['food_drink', 'topic-food'],
    ['arts_culture', 'topic-style'],
    ['community', 'topic-history'],
    ['sports_fitness', 'topic-history'],
    ['business_networking', 'topic-history'],
]);

export function eventTopic(category: string): TopicClass {
    return EVENT_TOPICS.get(category) ?? 'topic-none';
}

/** Quiz tags are free text, so only names that plainly belong to a topic are here. */
const TAG_TOPICS = new Map<string, TopicClass>([
    ['music', 'topic-music'],
    ['food', 'topic-food'],
    ['food & culture', 'topic-food'],
    ['art', 'topic-style'],
    ['style', 'topic-style'],
    ['fashion', 'topic-style'],
    ['books & film', 'topic-style'],
    ['history', 'topic-history'],
    ['community', 'topic-history'],
    ['geography', 'topic-history'],
    ['black british', 'topic-history'],
]);

/** The topic of the first tag that has one. */
export function quizTopic(tagNames: string[]): TopicClass {
    for (const name of tagNames) {
        const topic = TAG_TOPICS.get(name.trim().toLowerCase());

        if (topic) {
            return topic;
        }
    }

    return 'topic-none';
}

const QUIZ_PATTERNS: Record<TopicClass, PatternClass> = {
    'topic-music': 'pattern-check',
    'topic-food': 'pattern-diamond',
    'topic-style': 'pattern-weft',
    'topic-history': 'pattern-bars',
    'topic-none': 'pattern-bars',
};

export function quizPattern(topic: TopicClass): PatternClass {
    return QUIZ_PATTERNS[topic];
}

export type BusinessKind = {
    name: string;
    topic: TopicClass;
    pattern: PatternClass;
    /** `OrganizationType` values in this row. */
    types: readonly string[];
};

/** Rows of the businesses page, in order. */
const BUSINESS_KINDS: readonly BusinessKind[] = [
    { name: 'Food and drink', topic: 'topic-food', pattern: 'pattern-diamond', types: ['restaurant', 'bar'] },
    { name: 'Hair and style', topic: 'topic-style', pattern: 'pattern-check', types: ['barber', 'hair_salon'] },
    { name: 'Music', topic: 'topic-music', pattern: 'pattern-weft', types: ['night_club'] },
    { name: 'Community', topic: 'topic-history', pattern: 'pattern-bars', types: ['online_community'] },
];

/** Event organizers, dance crews, shops and "other" can belong to any topic. */
const OTHER_KINDS: BusinessKind = { name: 'Other kinds', topic: 'topic-none', pattern: 'pattern-bars', types: [] };

export function businessKind(organizationType: string): BusinessKind {
    return BUSINESS_KINDS.find((kind) => kind.types.includes(organizationType)) ?? OTHER_KINDS;
}

/** Sort businesses into their rows, keeping their order and leaving out empty rows. */
export function groupByKind<T extends { organization_type: string }>(businesses: T[]): { kind: BusinessKind; items: T[] }[] {
    return [...BUSINESS_KINDS, OTHER_KINDS]
        .map((kind) => ({ kind, items: businesses.filter((business) => businessKind(business.organization_type) === kind) }))
        .filter(({ items }) => items.length > 0);
}

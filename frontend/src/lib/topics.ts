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

/** `TopicColour` in `backend/apps/quizzes/models.py`. */
const COLOUR_TOPICS = new Map<string, TopicClass>([
    ['music', 'topic-music'],
    ['food', 'topic-food'],
    ['style', 'topic-style'],
    ['history', 'topic-history'],
]);

/**
 * Only for answers without a `kind`, from a backend that is one release behind.
 * Remove this list, and its use below, one release after the tag kinds are live.
 */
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

/** The colour of the first topic that has one. Staff choose it. Django sends the tags by name. */
export function quizTopic(tags: { name: string; kind?: string; colour?: string }[]): TopicClass {
    const hasKinds = tags.some(({ kind }) => kind);

    for (const { name, kind, colour } of tags) {
        const topic = hasKinds ? COLOUR_TOPICS.get(kind === 'topic' ? (colour ?? '') : '') : TAG_TOPICS.get(name.trim().toLowerCase());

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
    /** `OrganizationKind` value in the API. */
    value: string;
    name: string;
    topic: TopicClass;
    pattern: PatternClass;
    /** `OrganizationType` values in this row. */
    types: readonly string[];
};

/**
 * Rows of the businesses page, in order. Mirrors `ORGANIZATION_KIND_TYPES` in
 * `backend/apps/organizations/models.py`. Shops can sell anything, so they have no topic.
 */
export const BUSINESS_KINDS: readonly BusinessKind[] = [
    { value: 'food_drink', name: 'Food and drink', topic: 'topic-food', pattern: 'pattern-diamond', types: ['restaurant', 'bar'] },
    { value: 'hair_style', name: 'Hair and style', topic: 'topic-style', pattern: 'pattern-check', types: ['barber', 'hair_salon'] },
    { value: 'music', name: 'Music', topic: 'topic-music', pattern: 'pattern-weft', types: ['night_club', 'event_organizer', 'dance_crew'] },
    { value: 'community', name: 'Community', topic: 'topic-history', pattern: 'pattern-bars', types: ['online_community'] },
    { value: 'shops', name: 'Shops', topic: 'topic-none', pattern: 'pattern-diamond', types: ['retail_store'] },
    { value: 'other', name: 'Other kinds', topic: 'topic-none', pattern: 'pattern-bars', types: ['other'] },
];

export function businessKind(organizationType: string): BusinessKind {
    return BUSINESS_KINDS.find((kind) => kind.types.includes(organizationType)) ?? BUSINESS_KINDS[BUSINESS_KINDS.length - 1]!;
}

/** Sort businesses into their rows, keeping their order and leaving out empty rows. */
export function groupByKind<T extends { organization_type: string }>(businesses: T[]): { kind: BusinessKind; items: T[] }[] {
    return BUSINESS_KINDS.map((kind) => ({
        kind,
        items: businesses.filter((business) => businessKind(business.organization_type) === kind),
    })).filter(({ items }) => items.length > 0);
}

import Link from 'next/link';
import type { z } from 'zod';

import { HomeBand } from '@/components/home-band';
import { HomeEvents } from '@/components/home-events';
import { HomeHero } from '@/components/home-hero';
import { HomeNotice } from '@/components/home-notice';
import { HomeSections } from '@/components/home-sections';
import { TopicCloth, type Topic } from '@/components/topic-cloth';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';
import { siteShell } from '@/lib/site-config';

import { EventListSchema } from './events/_lib/schemas';
import { DailyQuestion } from './quizzes/_components/DailyQuestion';
import { QuizBlocks } from './quizzes/_components/QuizBlocks';
import { getDailyQuestion } from './quizzes/_lib/daily-question';
import { registrationHref } from './quizzes/_lib/registration-link';
import { QuizListSchema } from './quizzes/_lib/schemas';

const HERO_TITLE = '54 countries. How many do you know?';

const QUIZ_COUNT = 8;
const EVENT_COUNT = 4;

const topics: Topic[] = [
    { name: 'Music', text: 'Who made it, where it came from and where it is played now.', className: 'topic-music', span: 7 },
    { name: 'Food', text: 'Dishes, cooks and the places that serve them.', className: 'topic-food', span: 5 },
    { name: 'Art and style', text: 'Cloth, hair, painting and design.', className: 'topic-style', span: 4 },
    { name: 'History and community', text: 'Countries, languages, and the people next door.', className: 'topic-history', span: 8 },
];

/** For visitors who are not signed in. The lists need an account; the section says so once. */
const sections = [
    { title: 'Quizzes', href: '/quizzes', note: 'Music, food, style and history' },
    ...(EVENTS_AND_BRAND_SPACES_ENABLED
        ? [
              { title: 'Events', href: '/events', note: 'Nights out, classes and meet-ups' },
              { title: 'Brand Spaces', href: '/brand-spaces', note: 'Places to eat, shop and get your hair done' },
          ]
        : [{ title: 'Join a game', href: '/quizzes/join', note: 'Got a code? Play live with others' }]),
];

const NOTICES: Record<string, string> = {
    'account-deletion-scheduled':
        'Your account is scheduled for deletion and you have been signed out. Check your email for a link to cancel it.',
};

type HomePageProps = {
    searchParams: Promise<{ notice?: string | string[] }>;
};

/**
 * The first items of a list, or none when it cannot be loaded. `djangoGet`
 * throws a redirect to the login page when Django rejects the session; nobody
 * should be locked out of the homepage, so that counts as none too.
 */
async function firstItems<T>(path: string, schema: z.ZodType<{ results: T[] }>, count: number): Promise<T[]> {
    try {
        const result = await djangoGet(path, schema);

        return result.ok ? result.data.results.slice(0, count) : [];
    } catch {
        return [];
    }
}

/**
 * `/`: open to everyone. Signed-in visitors see real quizzes and events. The
 * lists need an account, so everyone else gets one question to play and where to
 * go next. The four topics stand in when there is nothing to play.
 */
export default async function HomePage({ searchParams }: HomePageProps) {
    const [{ notice }, accessToken] = await Promise.all([searchParams, readAccessToken()]);
    const isSignedIn = accessToken !== null;
    const noticeText = typeof notice === 'string' ? NOTICES[notice] : undefined;
    const [quizzes, events] = isSignedIn
        ? await Promise.all([
              firstItems('/quizzes/', QuizListSchema, QUIZ_COUNT),
              EVENTS_AND_BRAND_SPACES_ENABLED ? firstItems('/events/', EventListSchema, EVENT_COUNT) : [],
          ])
        : [[], []];
    const daily = isSignedIn ? null : await getDailyQuestion();

    return (
        <div className="home">
            {noticeText && <HomeNotice message={noticeText} />}
            <HomeHero
                content={{
                    title: HERO_TITLE,
                    body: siteShell.description,
                    action: isSignedIn
                        ? { label: 'Play a quiz', href: '/quizzes' }
                        : { label: 'Create an account to play', href: registrationHref(daily?.question.id) },
                }}
            />
            {quizzes.length > 0 ? (
                <div className="home-quizzes">
                    <QuizBlocks quizzes={quizzes} title="Got a few minutes? Pick a block." />
                    <Link href="/quizzes" className="btn btn-line">
                        See all quizzes
                    </Link>
                </div>
            ) : daily ? (
                <DailyQuestion data={daily} />
            ) : (
                <TopicCloth topics={topics} />
            )}
            {events.length > 0 ? <HomeEvents events={events} /> : null}
            {isSignedIn ? null : (
                <HomeSections
                    title="Look around"
                    body={
                        <>
                            You need a free account to look through these. Have one?{' '}
                            <Link href="/login" className="text-link">
                                Log in
                            </Link>
                        </>
                    }
                    sections={sections}
                />
            )}
            {EVENTS_AND_BRAND_SPACES_ENABLED ? (
                <HomeBand
                    title="Play from anywhere. Host from anywhere."
                    body="Events and businesses from every country are welcome here, listed by the people who run them."
                >
                    <Link href="/account/brand-spaces/new" className="btn">
                        Add your Brand Space
                    </Link>
                    <Link href="/account/hosting/new" className="btn btn-line">
                        Create event
                    </Link>
                </HomeBand>
            ) : (
                <HomeBand title="Play together, from anywhere." body="Pick a quiz, share the code and play it live with up to six people.">
                    <Link href="/quizzes" className="btn">
                        Pick a quiz
                    </Link>
                    <Link href="/quizzes/join" className="btn btn-line">
                        Join a game
                    </Link>
                </HomeBand>
            )}
        </div>
    );
}

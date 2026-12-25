import { HomeHero } from '@/components/home-hero';
import { HomeNotice } from '@/components/home-notice';
import { HomeSections } from '@/components/home-sections';
import { TopicCloth, type Topic } from '@/components/topic-cloth';
import { siteShell } from '@/lib/site-config';

const heroContent = {
    title: siteShell.tagline,
    body: 'Stories to read, quizzes to play, events to go to and businesses to visit. We are starting in Scandinavia.',
    action: { label: 'Create an account', href: '/registration' },
};

const topics: Topic[] = [
    { name: 'Music', text: 'Who made it, where it came from and where it is played now.', className: 'topic-music', span: 7 },
    { name: 'Food', text: 'Dishes, cooks and the places that serve them.', className: 'topic-food', span: 5 },
    { name: 'Art and style', text: 'Cloth, hair, painting and design.', className: 'topic-style', span: 4 },
    { name: 'History and community', text: 'Countries, languages, and the people next door.', className: 'topic-history', span: 8 },
];

// Real states only. Change a line when its section has something published.
const sections = [
    { title: 'Stories', href: '/stories', status: 'None published yet' },
    { title: 'Quizzes', href: '/quizzes', status: 'Log in to browse' },
    { title: 'Events', href: '/events', status: 'Log in to browse' },
    { title: 'Businesses', href: '/businesses', status: 'Log in to browse' },
];

const NOTICES: Record<string, string> = {
    'account-deletion-scheduled':
        'Your account is scheduled for deletion and you have been signed out. Check your email for a link to cancel it.',
};

type HomePageProps = {
    searchParams: Promise<{ notice?: string | string[] }>;
};

export default async function HomePage({ searchParams }: HomePageProps) {
    const { notice } = await searchParams;
    const noticeText = typeof notice === 'string' ? NOTICES[notice] : undefined;

    return (
        <div className="home">
            {noticeText && <HomeNotice message={noticeText} />}
            <HomeHero content={heroContent} />
            <TopicCloth topics={topics} />
            <HomeSections
                title="Still on the loom"
                body="These are the four parts we are building. No stories are published yet. You can look through quizzes, events and businesses once you log in."
                sections={sections}
            />
        </div>
    );
}

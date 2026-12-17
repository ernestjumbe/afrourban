import { getRuntimeConfig } from '@/lib/env';
import { HomeEmptyState } from '@/components/home-empty-state';
import { HomeHero } from '@/components/home-hero';
import { HomeNotice } from '@/components/home-notice';

const homeHeroContent = {
    eyebrow: 'City Notes',
    title: 'AfroUrban, after dark',
    body: 'A new editorial city guide is taking shape for the people, places, and late-night rituals that deserve more than filler copy.',
    supportingNote:
        'The first public surface stays deliberately spare while the wider archive, events, and organization layers are being prepared.',
};

const homeEmptyStateContent = {
    eyebrow: 'Intentional Empty State',
    title: 'Nothing is being padded for launch.',
    body: 'No listings are being faked for launch. This opening page is here to signal the visual language, not to pretend the city guide is already full.',
    supportingNote:
        'Published stories, event calendars, and trusted directories will appear here once they are ready to earn the space.',
};

const NOTICES: Record<string, string> = {
    'account-deletion-scheduled':
        'Your account is scheduled for deletion and you have been signed out. Check your email for a link to cancel it.',
};

type HomePageProps = {
    searchParams: Promise<{ notice?: string | string[] }>;
};

export default async function HomePage({ searchParams }: HomePageProps) {
    const runtimeConfig = getRuntimeConfig();
    const { notice } = await searchParams;
    const noticeText = typeof notice === 'string' ? NOTICES[notice] : undefined;

    return (
        <div className="homepage">
            {noticeText && <HomeNotice message={noticeText} />}
            <HomeHero content={homeHeroContent} />
            <HomeEmptyState content={homeEmptyStateContent} />
            <p className="homepage__meta">Serving from {runtimeConfig.siteUrl} on port {runtimeConfig.port}</p>
        </div>
    );
}
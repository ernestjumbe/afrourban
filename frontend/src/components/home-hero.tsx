import Link from 'next/link';

export type HomeHeroContent = {
    title: string;
    body: string;
    action: { label: string; href: string };
};

/** The one headline on the homepage, one supporting line and one action. */
export function HomeHero({ content }: { content: HomeHeroContent }) {
    return (
        <section className="home-hero" aria-labelledby="home-hero-title">
            <h1 className="home-hero__title" id="home-hero-title">
                {content.title}
            </h1>
            <div className="home-hero__side">
                <p className="home-hero__body">{content.body}</p>
                <Link href={content.action.href} className="btn">
                    {content.action.label}
                </Link>
            </div>
        </section>
    );
}

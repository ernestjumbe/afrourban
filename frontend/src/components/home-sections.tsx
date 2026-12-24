import Link from 'next/link';

export type HomeSection = {
    title: string;
    href: string;
    status: string;
};

type HomeSectionsProps = {
    title: string;
    body: string;
    sections: HomeSection[];
};

/** Links to each part of the site with its real state. Bare threads mark the empty ones. */
export function HomeSections({ title, body, sections }: HomeSectionsProps) {
    return (
        <section className="home-sections" aria-labelledby="home-sections-title">
            <div className="home-sections__intro">
                <h2 className="heading" id="home-sections-title">
                    {title}
                </h2>
                <p className="reading">{body}</p>
            </div>
            <ul className="home-sections__list">
                {sections.map((section) => (
                    <li key={section.href}>
                        <Link href={section.href} className="section-row">
                            <span aria-hidden="true" className="section-row__mark threads" />
                            <span className="section-row__title">{section.title}</span>
                            <span className="section-row__status">{section.status}</span>
                        </Link>
                    </li>
                ))}
            </ul>
        </section>
    );
}

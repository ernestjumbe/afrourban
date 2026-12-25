import type { ReactNode } from 'react';
import Link from 'next/link';

export type HomeSection = {
    title: string;
    href: string;
    /** What is there, in a few words. */
    note: string;
};

type HomeSectionsProps = {
    title: string;
    body: ReactNode;
    sections: HomeSection[];
};

/** Links to each part of the site with a few words on what is there. */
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
                            <span className="section-row__title">{section.title}</span>
                            <span className="section-row__note">{section.note}</span>
                        </Link>
                    </li>
                ))}
            </ul>
        </section>
    );
}

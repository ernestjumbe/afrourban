import Link from 'next/link';

import { formatLegalDate } from '../_lib/format';
import type { LegalPage } from '../_lib/schemas';
import { LEGAL_LINKS } from '../_lib/slugs';
import { LegalBlocks } from './LegalBlocks';

/**
 * Long-form legal document, following the Story Detail recipe
 * (`guide/RECIPES.md` §4): title and meta, a readable prose column, and a
 * side rail with the table of contents and links to the other legal pages.
 */
export function LegalDocument({ page }: { page: LegalPage }) {
    const sections = page.body.flatMap((block) => (block.type === 'section' ? [block.value] : []));

    return (
        <article className="legal-page">
            <header className="legal-page__header">
                <p className="legal-page__eyebrow">Legal</p>
                <h1 className="legal-page__title">{page.title}</h1>
                <p className="legal-page__meta">
                    <span>Version {page.version}</span>
                    <span aria-hidden="true">·</span>
                    <span>Effective {formatLegalDate(page.effective_date)}</span>
                </p>
            </header>

            <div className="legal-page__grid">
                <div className="legal-prose">
                    <LegalBlocks blocks={page.body} />
                </div>

                <aside className="legal-page__rail" aria-label="On this page">
                    {sections.length > 0 && (
                        <nav aria-labelledby="legal-toc-title">
                            <p id="legal-toc-title" className="legal-page__rail-title">
                                On this page
                            </p>
                            <ol className="legal-page__toc">
                                {sections.map((section) => (
                                    <li key={section.anchor}>
                                        <a href={`#${section.anchor}`}>{section.title}</a>
                                    </li>
                                ))}
                            </ol>
                        </nav>
                    )}
                    <nav aria-labelledby="legal-related-title">
                        <p id="legal-related-title" className="legal-page__rail-title">
                            Legal documents
                        </p>
                        <ul className="legal-page__toc">
                            {LEGAL_LINKS.map((link) => (
                                <li key={link.slug}>
                                    <Link href={link.href} aria-current={link.slug === page.document_type ? 'page' : undefined}>
                                        {link.label}
                                    </Link>
                                </li>
                            ))}
                        </ul>
                    </nav>
                </aside>
            </div>
        </article>
    );
}

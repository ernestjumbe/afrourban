import { displayFontClass } from '@/lib/display-font';

import { sanitizeLegalHtml } from '../_lib/sanitize';
import type { LegalBlock } from '../_lib/schemas';

/** Render legal page body blocks. Rich text is sanitised on the server before rendering. */
export function LegalBlocks({ blocks }: { blocks: LegalBlock[] }) {
    return (
        <>
            {blocks.map((block) => {
                switch (block.type) {
                    case 'heading':
                        return (
                            <h2 key={block.id} className={`legal-prose__heading ${displayFontClass(block.value)}`}>
                                {block.value}
                            </h2>
                        );
                    case 'paragraph':
                        return (
                            <div
                                key={block.id}
                                className="legal-prose__rich"
                                dangerouslySetInnerHTML={{ __html: sanitizeLegalHtml(block.value) }}
                            />
                        );
                    case 'section':
                        return (
                            <section key={block.id} id={block.value.anchor} className="legal-prose__section" aria-labelledby={`${block.value.anchor}-title`}>
                                <h2 id={`${block.value.anchor}-title`} className={`legal-prose__heading ${displayFontClass(block.value.title)}`}>
                                    {block.value.title}
                                </h2>
                                <div
                                    className="legal-prose__rich"
                                    dangerouslySetInnerHTML={{ __html: sanitizeLegalHtml(block.value.body) }}
                                />
                            </section>
                        );
                    default:
                        return null;
                }
            })}
        </>
    );
}

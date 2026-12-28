import type { ReactNode } from 'react';

import { displayFontClass } from '@/lib/display-font';
import { imageSources } from '@/lib/images/sources';

export type IdentityHeaderProps = {
    title: string;
    /** `h1` when the person or organization is what the page is about. */
    headingLevel?: 'h1' | 'h2';
    /** Plain line under the title, e.g. `Organization, Nonprofit`. */
    caption?: string;
    coverUrl?: string | null;
    /** The small file of the same cover, for small screens. */
    coverSmallUrl?: string | null;
    imageUrl?: string | null;
    imageShape?: 'circle' | 'square';
    /** Placeholder text when there is no image; derived from `title` when omitted. */
    initials?: string;
    /** Optional action row. */
    children?: ReactNode;
};

export function deriveInitials(title: string): string {
    const words = title.trim().split(/\s+/).filter(Boolean);

    return words
        .slice(0, 2)
        .map((word) => word[0]?.toUpperCase() ?? '')
        .join('');
}

/**
 * Header for a person or organization: cover, picture, name and an optional
 * action row. An organization without a cover has a band of bare threads. Media is served by
 * the Django host, so plain `<img>` is used instead of `next/image`.
 */
export function IdentityHeader({ title, headingLevel: Heading = 'h2', caption, coverUrl, coverSmallUrl, imageUrl, imageShape = 'circle', initials, children }: IdentityHeaderProps) {
    // Bare threads mean `nothing here yet`, and a person never gets a cover.
    const hasCover = imageShape === 'square';
    const fallbackInitials = initials?.trim() || deriveInitials(title);

    return (
        <section>
            {coverUrl ? (
                // eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host
                <img {...imageSources('cover', coverUrl, coverSmallUrl, '(min-width: 960px) 960px, 100vw')} alt="" className="block aspect-[16/5] min-h-[160px] w-full object-cover" />
            ) : hasCover ? (
                <div aria-hidden="true" data-testid="identity-header-cover-placeholder" className="threads h-24 w-full" />
            ) : null}

            <div className={`${coverUrl || hasCover ? 'mt-6 ' : ''}flex flex-col gap-6 md:flex-row md:items-center md:gap-8`}>
                <div className={`portrait h-28 w-28 text-[40px] md:h-36 md:w-36 md:text-[48px] ${imageShape === 'circle' ? 'portrait--circle' : ''}`}>
                    {imageUrl ? (
                        // eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host
                        <img src={imageUrl} alt={`${title} ${imageShape === 'circle' ? 'avatar' : 'logo'}`} />
                    ) : (
                        <span aria-hidden="true" data-testid="identity-header-initials">
                            {fallbackInitials}
                        </span>
                    )}
                </div>

                <div className="min-w-0 flex-1">
                    <Heading className={`heading ${displayFontClass(title)}`}>{title}</Heading>
                    {caption ? <p className="mt-2 mb-0 text-ink-muted">{caption}</p> : null}
                </div>

                {children ? <div className="flex flex-wrap items-center gap-3">{children}</div> : null}
            </div>
        </section>
    );
}

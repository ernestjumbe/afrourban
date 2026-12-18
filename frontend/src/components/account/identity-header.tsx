import type { ReactNode } from 'react';

export type IdentityHeaderProps = {
    title: string;
    eyebrow?: string;
    /** Terracotta category chip, e.g. an organization type. */
    chip?: string;
    coverUrl?: string | null;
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
 * Identity-led header (RECIPES §5): cover banner, overlapping avatar or logo,
 * serif title, and an optional action row. Media is served by the Django host,
 * so plain `<img>` is used instead of `next/image`.
 */
export function IdentityHeader({
    title,
    eyebrow,
    chip,
    coverUrl,
    imageUrl,
    imageShape = 'circle',
    initials,
    children,
}: IdentityHeaderProps) {
    const radius = imageShape === 'circle' ? 'rounded-full' : 'rounded-[24px]';
    const fallbackInitials = initials?.trim() || deriveInitials(title);

    return (
        <section className="relative w-full text-white">
            <div className="relative aspect-[16/5] min-h-[160px] w-full overflow-hidden rounded-[24px] border border-white/[0.08]">
                {coverUrl ? (
                    <>
                        {/* eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host */}
                        <img src={coverUrl} alt="" className="h-full w-full object-cover" />
                        <div aria-hidden="true" className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/25 to-transparent" />
                    </>
                ) : (
                    <div
                        aria-hidden="true"
                        data-testid="identity-header-cover-placeholder"
                        className="h-full w-full bg-[#141414] bg-[radial-gradient(circle_at_15%_20%,rgba(212,160,23,0.14),transparent_45%),radial-gradient(circle_at_85%_80%,rgba(198,93,62,0.12),transparent_40%)]"
                    />
                )}
                <div aria-hidden="true" className="absolute inset-x-0 bottom-0 h-[3px] bg-[var(--color-gold)]/80" />
            </div>

            <div className="relative -mt-14 px-6 md:-mt-20 md:px-10">
                <div className="flex flex-col gap-5 md:flex-row md:items-end md:gap-8">
                    <div
                        className={`relative h-28 w-28 shrink-0 overflow-hidden ${radius} bg-[#1f1f1f] ring-4 ring-[#0e0e0e] md:h-36 md:w-36`}
                    >
                        {imageUrl ? (
                            // eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host
                            <img src={imageUrl} alt={`${title} ${imageShape === 'circle' ? 'avatar' : 'logo'}`} className="h-full w-full object-cover" />
                        ) : (
                            <span
                                aria-hidden="true"
                                data-testid="identity-header-initials"
                                className="flex h-full w-full items-center justify-center font-[family-name:var(--font-display)] text-[40px] font-bold text-[var(--color-gold)] md:text-[48px]"
                            >
                                {fallbackInitials}
                            </span>
                        )}
                        <div aria-hidden="true" className={`pointer-events-none absolute inset-0 ${radius} ring-2 ring-inset ring-[var(--color-gold)]/40`} />
                    </div>

                    <div className="min-w-0 flex-1 md:pb-3">
                        {eyebrow ? (
                            <p className="m-0 text-[11px] font-bold uppercase tracking-[2px] text-[var(--color-gold)]">{eyebrow}</p>
                        ) : null}
                        <h2 className="mt-2 mb-0 break-words font-[family-name:var(--font-display)] text-[36px] font-bold leading-[1.05] tracking-[-0.5px] md:text-[52px]">
                            {title}
                        </h2>
                        {chip ? (
                            <span className="mt-3 inline-flex items-center rounded-full border border-[var(--color-terracotta)]/40 bg-[var(--bg-tag)] px-3 py-1 text-[10.5px] font-bold uppercase tracking-[1.5px] text-[var(--color-terracotta)]">
                                {chip}
                            </span>
                        ) : null}
                    </div>

                    {children ? <div className="flex flex-wrap items-center gap-3 md:pb-3">{children}</div> : null}
                </div>
            </div>
        </section>
    );
}

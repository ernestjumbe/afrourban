import type { Metadata } from 'next';

import { siteShell } from '@/lib/site-config';

import { sharePage, type SharePageKey } from './pages';

export const SHARE_IMAGE_SIZE = { width: 1200, height: 630 };

type ShareTags = {
    title: string;
    description: string;
    path?: string;
    image: string;
    /** The words on the image, call to action included. */
    imageAlt: string;
};

/**
 * Open Graph and Twitter tags. A page's `openGraph` replaces the whole one of
 * its layout, so every page needs the full set. Addresses are relative to
 * `metadataBase` in the root layout.
 */
function shareTags({ title, description, path, image, imageAlt }: ShareTags): Pick<Metadata, 'openGraph' | 'twitter'> {
    const images = [{ url: image, ...SHARE_IMAGE_SIZE, type: 'image/png', alt: imageAlt }];

    return {
        openGraph: { type: 'website', siteName: siteShell.wordmark, locale: 'en_GB', title, description, images, ...(path ? { url: path } : {}) },
        twitter: { card: 'summary_large_image', title, description, images },
    };
}

/** `['Know them?', 'Try a quiz']` → `Know them? Try a quiz.` */
function sentences(parts: string[]): string {
    return parts.filter(Boolean).map((part) => (/[.?!…]$/.test(part) ? part : `${part}.`)).join(' ');
}

/** Title, description and share tags of a page. `extra` adds to them, for example `robots`. */
export function pageMetadata(key: SharePageKey, extra: Metadata = {}): Metadata {
    const { title, description, path, headline, action } = sharePage(key);

    return {
        title,
        description,
        ...shareTags({ title, description, path, image: `/og/${key}.png`, imageAlt: sentences([headline ?? title, action]) }),
        ...extra,
    };
}

export type ShareItem = {
    title: string;
    /** One line of facts. */
    text: string;
    action: string;
};

/** The same for one quiz, event or business. `path` is its address, and its image is at the same one under `/og`. */
export function itemMetadata(item: ShareItem, path: string, extra: Metadata = {}): Metadata {
    const { title, text: description, action } = item;

    return {
        title,
        description,
        ...shareTags({ title, description, path, image: `/og${path}.png`, imageAlt: sentences([title, description, action]) }),
        ...extra,
    };
}

const TEXT_MAX_LENGTH = 160;

/** The start of a longer text on one line, cut between words. */
export function shortText(text: string, maxLength = TEXT_MAX_LENGTH): string {
    const line = text.replace(/\s+/g, ' ').trim();

    if (line.length <= maxLength) {
        return line;
    }

    const cut = line.slice(0, maxLength - 1);
    const space = cut.lastIndexOf(' ');

    return `${(space > 0 ? cut.slice(0, space) : cut).replace(/[\s.,;:]+$/, '')}…`;
}

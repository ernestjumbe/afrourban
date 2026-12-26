import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { ImageResponse } from 'next/og';

import { parseId } from '@/lib/parse-id';
import type { ApiResult } from '@/lib/api/django-client';
import { SHARE_IMAGE_SIZE } from '@/lib/share/metadata';
import { sharePage, type SharePageKey } from '@/lib/share/pages';

import { DISPLAY_FONT, ShareCard, TEXT_FONT, type ShareCardProps } from './ShareCard';

type Card = Omit<ShareCardProps, 'logo'>;

/** Read once: the files are part of the build. */
let assets: ReturnType<typeof readAssets> | undefined;

async function readAssets() {
    // Whole literal paths, so the build finds the files and copies them into the standalone output.
    const [display, text, textBold, ethiopic, white, ink] = await Promise.all([
        readFile(path.join(process.cwd(), 'src/app/fonts/FamiljenGrotesk-700.ttf')),
        readFile(path.join(process.cwd(), 'src/app/fonts/SourceSans3-400.ttf')),
        readFile(path.join(process.cwd(), 'src/app/fonts/SourceSans3-700.ttf')),
        readFile(path.join(process.cwd(), 'src/app/fonts/NotoSansEthiopic-700.ttf')),
        readFile(path.join(process.cwd(), 'public/brand/lockup-white.svg'), 'base64'),
        readFile(path.join(process.cwd(), 'public/brand/lockup-ink.svg'), 'base64'),
    ]);

    return {
        fonts: [
            { name: DISPLAY_FONT, data: display, weight: 700 as const },
            { name: TEXT_FONT, data: text, weight: 400 as const },
            { name: TEXT_FONT, data: textBold, weight: 700 as const },
            // Used by itself for letters that the fonts above lack.
            { name: 'Noto Sans Ethiopic', data: ethiopic, weight: 700 as const },
        ],
        logos: { white: `data:image/svg+xml;base64,${white}`, ink: `data:image/svg+xml;base64,${ink}` },
    };
}

/** The fonts and logos every image uses. */
export function loadShareAssets(): ReturnType<typeof readAssets> {
    assets ??= readAssets();

    return assets;
}

/** An hour, so a changed title shows up the same day. */
const CACHE_CONTROL = 'public, max-age=3600';

async function renderCard(card: Card, cacheControl = CACHE_CONTROL): Promise<Response> {
    const { fonts, logos } = await loadShareAssets();
    // Gold is the one background that takes dark text.
    const logo = card.item?.fill && card.item.topic === 'topic-food' ? logos.ink : logos.white;

    return new ImageResponse(<ShareCard {...card} logo={logo} />, {
        ...SHARE_IMAGE_SIZE,
        fonts,
        headers: { 'Cache-Control': cacheControl },
    });
}

export function renderPageCard(key: SharePageKey, cacheControl?: string): Promise<Response> {
    const { title, description, headline, action } = sharePage(key);

    return renderCard({ title: headline ?? title, text: description, action }, cacheControl);
}

const PNG = /\.png$/;

/** `home.png` → `home`, or null for any other kind of file. */
export function pngName(file: string): string | null {
    return PNG.test(file) ? file.replace(PNG, '') : null;
}

/**
 * The image of one quiz, event or business, from what anyone may see of it.
 * One that does not exist is a 404. When Django does not answer, the general
 * card stands in and is not kept.
 */
export async function renderItemCard<T>(
    file: string,
    load: (id: number) => Promise<ApiResult<T>>,
    toCard: (data: T) => Card,
    fallback: SharePageKey,
): Promise<Response> {
    const id = parseId(pngName(file));
    const result = id ? await load(id) : null;

    if (!result || (!result.ok && result.status === 404)) {
        return new Response(null, { status: 404 });
    }

    return result.ok ? renderCard(toCard(result.data)) : renderPageCard(fallback, 'no-store');
}

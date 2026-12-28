import { isSharePageKey, SHARE_PAGES } from '@/lib/share/pages';

import { pngName, renderPageCard } from '../_lib/render';

/** Drawn once, during the build. */
export const dynamic = 'force-static';
export const dynamicParams = false;

export function generateStaticParams() {
    return Object.keys(SHARE_PAGES).filter(isSharePageKey).map((key) => ({ card: `${key}.png` }));
}

/** `/og/<page>.png`: the share image of a page that is the same for everyone. */
export async function GET(_request: Request, { params }: { params: Promise<{ card: string }> }) {
    const key = pngName((await params).card);

    return key && isSharePageKey(key) ? renderPageCard(key) : new Response(null, { status: 404 });
}

import { eventShare, getPublicEvent } from '@/app/events/_lib/share';
import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';
import { eventTopic } from '@/lib/topics';

import { renderItemCard } from '../../_lib/render';

/** `/og/events/<id>.png` */
export async function GET(_request: Request, { params }: { params: Promise<{ file: string }> }) {
    if (!EVENTS_AND_BRAND_SPACES_ENABLED) {
        return new Response(null, { status: 404 });
    }

    return renderItemCard(
        (await params).file,
        getPublicEvent,
        (event) => ({ ...eventShare(event), item: { topic: eventTopic(event.category), pattern: 'pattern-bars', fill: true } }),
        'event',
    );
}

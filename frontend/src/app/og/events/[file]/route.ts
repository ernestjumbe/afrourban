import { eventShare, getPublicEvent } from '@/app/events/_lib/share';
import { eventTopic } from '@/lib/topics';

import { renderItemCard } from '../../_lib/render';

/** `/og/events/<id>.png` */
export async function GET(_request: Request, { params }: { params: Promise<{ file: string }> }) {
    return renderItemCard(
        (await params).file,
        getPublicEvent,
        (event) => ({ ...eventShare(event), item: { topic: eventTopic(event.category), pattern: 'pattern-bars', fill: true } }),
        'event',
    );
}

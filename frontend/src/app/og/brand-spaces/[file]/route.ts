import { businessShare, getPublicBusiness } from '@/app/brand-spaces/_lib/share';
import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';
import { businessKind } from '@/lib/topics';

import { renderItemCard } from '../../_lib/render';

/** `/og/brand-spaces/<id>.png` */
export async function GET(_request: Request, { params }: { params: Promise<{ file: string }> }) {
    if (!EVENTS_AND_BRAND_SPACES_ENABLED) {
        return new Response(null, { status: 404 });
    }

    return renderItemCard(
        (await params).file,
        getPublicBusiness,
        (business) => {
            const { topic, pattern } = businessKind(business.organization_type);

            return { ...businessShare(business), item: { topic, pattern, fill: false } };
        },
        'brand-space',
    );
}

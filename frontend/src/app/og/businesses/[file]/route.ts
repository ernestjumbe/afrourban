import { businessShare, getPublicBusiness } from '@/app/businesses/_lib/share';
import { businessKind } from '@/lib/topics';

import { renderItemCard } from '../../_lib/render';

/** `/og/businesses/<id>.png` */
export async function GET(_request: Request, { params }: { params: Promise<{ file: string }> }) {
    return renderItemCard(
        (await params).file,
        getPublicBusiness,
        (business) => {
            const { topic, pattern } = businessKind(business.organization_type);

            return { ...businessShare(business), item: { topic, pattern, fill: false } };
        },
        'business',
    );
}

import { cache } from 'react';
import type { z } from 'zod';

import { djangoPublicGet } from '@/lib/api/django-client';
import { shortText, type ShareItem } from '@/lib/share/metadata';

import { OrganizationPublicSchema } from '../../account/brand-spaces/_lib/schemas';

type PublicBusiness = z.infer<typeof OrganizationPublicSchema>;

/** What anyone may see of a business. The page and its tags share one request. */
export const getPublicBusiness = cache((businessId: number) =>
    djangoPublicGet(`/organizations/${businessId}/summary/`, OrganizationPublicSchema),
);

export function businessShare(business: PublicBusiness): ShareItem {
    return { title: business.name, text: shortText(business.description), action: 'See this Brand Space' };
}

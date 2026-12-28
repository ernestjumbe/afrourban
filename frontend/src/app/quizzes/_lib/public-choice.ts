import { publicMediaUrl } from '@/lib/api/media';

import type { Choice } from './schemas';

/** Server only. Turns both picture addresses of a choice into ones the browser can reach. */
export function toPublicChoice<T extends Choice>(choice: T): T {
    return { ...choice, image_url: publicMediaUrl(choice.image_url), image_small_url: publicMediaUrl(choice.image_small_url) };
}

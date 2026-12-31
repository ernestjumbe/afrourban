import { publicMediaUrl } from '@/lib/api/media';

import type { Choice, QuestionImageData } from './schemas';

function withPublicImage<T extends QuestionImageData | Choice>(item: T): T {
    return { ...item, image_url: publicMediaUrl(item.image_url), image_small_url: publicMediaUrl(item.image_small_url) };
}

/** Server only. Turns the picture addresses of a question and its choices into ones the browser can reach. */
export function toPublicQuestion<T extends QuestionImageData & { choices: Choice[] }>(question: T): T {
    return { ...withPublicImage(question), choices: question.choices.map(withPublicImage) };
}

import { imageSources } from '@/lib/images/sources';

import type { Choice } from '../_lib/schemas';

/** A choice is either text or a picture. Pictures have no description of their own, so they go by number. */
export function ChoiceLabel({ choice, number }: { choice: Choice; number: number }) {
    return choice.image_url ? (
        // eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host
        <img {...imageSources('quizChoice', choice.image_url, choice.image_small_url, '300px')} alt={`Picture ${number}`} className="answer__image" />
    ) : (
        <span>{choice.text}</span>
    );
}

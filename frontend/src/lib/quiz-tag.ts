import { z } from 'zod';

/**
 * A tag inside a quiz. `kind` is `topic`, `period` or `other`, and `colour` is only set on topics.
 * A backend from before the tag kinds sends only `id` and `name`. The member profile sends no `slug` and no `position`.
 */
export const QuizTagSchema = z.object({
    id: z.number().int(),
    name: z.string(),
    slug: z.string().optional(),
    kind: z.string().optional(),
    colour: z.string().optional(),
    /** Order of the periods, the earliest first. */
    position: z.number().int().optional(),
});

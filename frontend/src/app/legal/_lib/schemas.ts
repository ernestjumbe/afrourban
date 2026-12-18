import { z } from 'zod';

// Response shape of GET /api/v1/legal/pages/<document_type>/.

export const LegalHeadingBlockSchema = z.object({
    type: z.literal('heading'),
    id: z.string(),
    value: z.string(),
});

export const LegalParagraphBlockSchema = z.object({
    type: z.literal('paragraph'),
    id: z.string(),
    /** Rich-text HTML from Wagtail; sanitise before rendering. */
    value: z.string(),
});

export const LegalSectionBlockSchema = z.object({
    type: z.literal('section'),
    id: z.string(),
    value: z.object({
        anchor: z.string().regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/),
        title: z.string(),
        /** Rich-text HTML from Wagtail; sanitise before rendering. */
        body: z.string(),
    }),
});

export const LegalBlockSchema = z.discriminatedUnion('type', [
    LegalHeadingBlockSchema,
    LegalParagraphBlockSchema,
    LegalSectionBlockSchema,
]);

export const LegalPageSchema = z.object({
    title: z.string(),
    document_type: z.enum(['terms', 'privacy', 'cookies']),
    version: z.string(),
    effective_date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
    summary_of_changes: z.string(),
    last_published_at: z.string().nullable(),
    body: z.array(LegalBlockSchema),
});

export type LegalBlock = z.infer<typeof LegalBlockSchema>;
export type LegalPage = z.infer<typeof LegalPageSchema>;

/** Response of POST /api/v1/legal/terms/accept/ (201). */
export const TermsAcceptSuccessSchema = z.object({
    version: z.string(),
    accepted_at: z.string(),
});

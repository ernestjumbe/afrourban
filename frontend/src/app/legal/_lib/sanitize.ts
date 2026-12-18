import sanitizeHtml from 'sanitize-html';

/**
 * Allow only the markup Wagtail's legal rich-text editor can produce
 * (see backend `apps/legal/blocks.py` RICH_TEXT_FEATURES). Everything else,
 * including scripts, styles and event handlers, is stripped.
 */
const OPTIONS: sanitizeHtml.IOptions = {
    allowedTags: ['p', 'br', 'b', 'strong', 'i', 'em', 'a', 'ol', 'ul', 'li', 'h3', 'h4'],
    allowedAttributes: { a: ['href', 'rel', 'target'] },
    allowedSchemes: ['http', 'https', 'mailto', 'tel'],
    allowProtocolRelative: false,
    transformTags: {
        a: (tagName, attribs) => {
            const isExternal = /^https?:\/\//.test(attribs.href ?? '');

            return {
                tagName,
                attribs: isExternal ? { ...attribs, rel: 'noopener noreferrer', target: '_blank' } : attribs,
            };
        },
    },
};

export function sanitizeLegalHtml(html: string): string {
    return sanitizeHtml(html, OPTIONS);
}

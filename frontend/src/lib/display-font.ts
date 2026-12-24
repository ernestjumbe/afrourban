/*
 * Latin letters Familjen Grotesk does not have, such as ɔ ɛ ɖ ṣ ṅ ɓ ɗ.
 * Listed from the font files in src/app/fonts; check again if they change.
 */
const MISSING_FROM_DISPLAY_FONT =
    /[\u0132\u0133\u0149\u017f-\u018e\u0190\u0191\u0193-\u019f\u01a2-\u01ae\u01b1-\u01c3\u01cd-\u01e5\u01e8\u01e9\u01ec-\u01f9\u021c-\u0229\u022e\u022f\u0234-\u0236\u0238-\u0258\u025a-\u02af\u0302\u0305-\u0307\u030a-\u0322\u0324-\u036f\u1e00-\u1e7f\u1e86-\u1e9d\u1e9f\u1efa-\u1eff\u2c60-\u2c7f\ua720-\ua7ff]/u;

/** True when the headline font would have to borrow a letter from another font. */
export function needsTextFont(text: string): boolean {
    return MISSING_FROM_DISPLAY_FONT.test(text.normalize('NFC'));
}

/**
 * Class for a heading whose text comes from people or the CMS. One missing
 * letter moves the whole heading to Source Sans 3, so a name is never set in
 * two fonts at once.
 */
export function displayFontClass(text: string): string {
    return needsTextFont(text) ? 'is-text-font' : '';
}

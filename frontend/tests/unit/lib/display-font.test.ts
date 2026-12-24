import { describe, expect, it } from 'vitest';

import { displayFontClass, needsTextFont } from '@/lib/display-font';

describe('needsTextFont', () => {
    it.each(['Ɛdwene mmɔ', 'Ọṣun', 'Ɖeka', 'Ṅgọzi', 'Ɓala', 'Aɗamu', 'Ƙano', 'O\u0323s\u0323un'])(
        'is true for %s, which has a letter the headline font lacks',
        (text) => {
            expect(needsTextFont(text)).toBe(true);
        },
    );

    it.each(['AfroUrban', 'Ọlá', 'Ngũgĩ', 'Kigali é Köpenhamn', 'Æbleskiver på Nørrebro', 'Ŋaro', ''])('is false for %s', (text) => {
        expect(needsTextFont(text)).toBe(false);
    });

    it('returns the class that sets the whole heading in the text font', () => {
        expect(displayFontClass('Ọṣun')).toBe('is-text-font');
        expect(displayFontClass('Lagos')).toBe('');
    });
});

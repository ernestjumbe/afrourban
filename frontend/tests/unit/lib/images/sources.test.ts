import { expect, it } from 'vitest';

import { imageSources } from '@/lib/images/sources';

it('offers both files, and only the large one for an older image', () => {
    expect(imageSources('cover', '/l.webp', '/s.webp', '100vw')).toEqual({ src: '/l.webp', srcSet: '/s.webp 960w, /l.webp 1920w', sizes: '100vw' });
    expect(imageSources('quizChoice', '/l.webp', '/s.webp', '300px').srcSet).toBe('/s.webp 600w, /l.webp 1200w');
    expect(imageSources('cover', '/old.png', null, '100vw')).toEqual({ src: '/old.png' });
});

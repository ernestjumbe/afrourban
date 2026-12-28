import { cleanup, render } from '@testing-library/react';
import { afterEach, expect, it } from 'vitest';

import { ChoiceLabel } from '@/app/quizzes/_components/ChoiceLabel';
import { MemberPicture } from '@/components/members/MemberRow';

afterEach(cleanup);

const image = (container: HTMLElement) => container.querySelector('img');

it('shows the small picture of a person, or the large one of before resizing', () => {
    const person = { username: 'amara', name: 'Amara', avatar: '/large.webp' };

    expect(image(render(<MemberPicture member={{ ...person, avatar_small: '/small.webp' }} />).container)).toHaveAttribute('src', '/small.webp');
    expect(image(render(<MemberPicture member={{ ...person, avatar_small: null }} />).container)).toHaveAttribute('src', '/large.webp');
});

it('offers both files of a quiz picture', () => {
    const choice = { id: 1, text: null, image_url: '/large.webp', image_small_url: '/small.webp' };

    expect(image(render(<ChoiceLabel choice={choice} number={1} />).container)).toHaveAttribute('srcset', '/small.webp 600w, /large.webp 1200w');
});

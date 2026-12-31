import { render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';

import { ReviewedQuestions } from '@/app/quizzes/_components/ReviewedQuestions';

vi.mock('@/lib/env', () => ({ getReservedServerConfig: () => ({ apiUrl: 'http://django:8000/api/v1' }) }));

const question = {
    position: 1,
    question_id: 9,
    text: 'Which city is this?',
    outcome: 'correct' as const,
    selected_choice_id: 1,
    correct_choice_id: 1,
    choices: [{ id: 1, text: 'Accra', image_url: null }],
};

it('shows the image with its credit, from an address the browser can reach', () => {
    render(
        <ReviewedQuestions
            questions={[
                {
                    ...question,
                    image_url: 'http://django:8000/media/tower.webp',
                    image_small_url: 'http://django:8000/media/tower-small.webp',
                    image_description: 'A tower',
                    image_credit: 'Photo: Ama',
                },
            ]}
        />,
    );
    const image = screen.getByRole('img', { name: 'A tower' });
    expect(image).toHaveAttribute('src', '/media/tower-small.webp');
    expect(image).toHaveAttribute('loading', 'lazy');
    expect(screen.getByText('Photo: Ama')).toBeInTheDocument();
});

it('needs no image, also from an older backend', () => {
    render(<ReviewedQuestions questions={[question]} />);
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
    expect(screen.getByText('Accra')).toBeInTheDocument();
});

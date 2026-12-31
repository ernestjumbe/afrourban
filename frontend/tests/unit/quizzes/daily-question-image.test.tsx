import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';

import { DailyQuestion } from '@/app/quizzes/_components/DailyQuestion';
import { getDailyQuestion } from '@/app/quizzes/_lib/daily-question';
import { checkDailyAnswerAction } from '@/app/quizzes/actions';
import { djangoPublicGet } from '@/lib/api/django-client';

import { questionImage } from './dialog';

vi.mock('@/app/quizzes/actions', () => ({ checkDailyAnswerAction: vi.fn() }));
vi.mock('@/lib/env', () => ({ getReservedServerConfig: () => ({ apiUrl: 'http://django:8000/api/v1' }) }));
vi.mock('@/lib/api/django-client', () => ({ djangoPublicGet: vi.fn() }));

const data = {
    question: { id: 20, text: 'Which city?', choices: [{ id: 77, text: 'Accra', image_url: null }], ...questionImage },
    quiz: { id: 4, title: 'Cities', difficulty: 'easy', question_count: 4, tags: [] },
};
const check = vi.mocked(checkDailyAnswerAction);

beforeEach(() => {
    check.mockReset();
});

it('shows the credit only after a successful answer', async () => {
    check.mockResolvedValueOnce({ ok: false, message: 'Try again.' });
    check.mockResolvedValueOnce({ ok: true, isCorrect: true, correctChoiceId: 77, imageCredit: 'Photo: Ama' });
    render(<DailyQuestion data={data} />);
    expect(screen.getByRole('img', { name: 'A tower beside a river' })).toBeInTheDocument();
    expect(screen.queryByText('Photo: Ama')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Accra' }));
    expect(await screen.findByText('Try again.')).toBeInTheDocument();
    expect(screen.queryByText('Photo: Ama')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Accra' }));
    expect(await screen.findByText('Photo: Ama')).toBeInTheDocument();
});

it('gets an image address that the browser can reach', async () => {
    const question = { ...data.question, image_url: 'http://django:8000/media/tower.webp', image_small_url: 'https://media.example/t.webp' };
    vi.mocked(djangoPublicGet).mockResolvedValue({ ok: true, status: 200, data: { ...data, question } });

    expect((await getDailyQuestion())?.question).toMatchObject({ image_url: '/media/tower.webp', image_small_url: 'https://media.example/t.webp' });
});

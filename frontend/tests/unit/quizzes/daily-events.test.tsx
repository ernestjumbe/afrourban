import { render, waitFor } from '@testing-library/react';
import { StrictMode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { POST } from '@/app/api/question-of-the-day/shown/route';
import { DailyQuestion } from '@/app/quizzes/_components/DailyQuestion';
import { countDailyEvent } from '@/app/quizzes/_lib/daily-events';
import { registrationHref } from '@/app/quizzes/_lib/registration-link';

vi.mock('@/app/quizzes/actions', () => ({ checkDailyAnswerAction: vi.fn() }));
vi.mock('@/lib/env', () => ({ getReservedServerConfig: () => ({ apiUrl: 'http://django/api/v1' }) }));

const fetchMock = vi.fn();
const data = {
    question: { id: 20, text: 'Who makes adire?', choices: [{ id: 78, text: 'Yoruba', image_url: null }] },
    quiz: { id: 3, title: 'Cloth', difficulty: 'easy', question_count: 5, tags: [] },
} as unknown as Parameters<typeof DailyQuestion>[0]['data'];

beforeEach(() => {
    fetchMock.mockReset().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal('fetch', fetchMock);
});

afterEach(() => vi.unstubAllGlobals());

function shown(body: string) {
    return POST(new Request('http://site/api/question-of-the-day/shown', { method: 'POST', body }));
}

describe('totals of the question of the day', () => {
    it('counts one visit with only the question', async () => {
        render(
            <StrictMode>
                <DailyQuestion data={data} />
            </StrictMode>,
        );

        await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
        const [url, init] = fetchMock.mock.calls[0];
        expect(url).toBe('/api/question-of-the-day/shown');
        expect(JSON.parse(init.body)).toEqual({ questionId: 20 });
    });

    it('passes the question on to Django', async () => {
        expect((await shown('{"questionId":20}')).status).toBe(204);

        const [url, init] = fetchMock.mock.calls[0];
        expect(url).toBe('http://django/api/v1/quizzes/question-of-the-day/events/');
        expect(JSON.parse(init.body)).toEqual({ question_id: 20, event: 'shown' });
    });

    it.each(['', 'null', '{}', '{"questionId":"1 or 1"}'])('ignores a bad body: %s', async (body) => {
        expect((await shown(body)).status).toBe(204);
        expect(fetchMock).not.toHaveBeenCalled();
    });

    it('never fails when Django cannot be reached', async () => {
        fetchMock.mockRejectedValue(new Error('down'));

        await expect(countDailyEvent(20, 'signed_up')).resolves.toBeUndefined();
    });

    it('says in the sign-up link which question it was', () => {
        expect(registrationHref(20)).toBe('/registration?question=20');
        expect(registrationHref(undefined)).toBe('/registration');
    });
});

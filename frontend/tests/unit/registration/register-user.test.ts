// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('@/lib/env', () => ({ getReservedServerConfig: () => ({ apiUrl: 'http://django/api/v1' }) }));

vi.mock('next/server', () => ({ after: (work: () => unknown) => void work() }));

import { registerUser } from '@/app/registration/actions';

const fetchMock = vi.fn();

function form(dateOfBirth: string) {
    const formData = new FormData();
    const values = {
        username: 'kwame_m',
        email: 'kwame@example.com',
        dateOfBirth,
        password: 'TestPass123!',
        passwordConfirm: 'TestPass123!',
        authMethod: 'password',
        acceptedTerms: 'true',
    };

    for (const [key, value] of Object.entries(values)) {
        formData.set(key, value);
    }

    return formData;
}

beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
});

afterEach(() => {
    vi.unstubAllGlobals();
});

describe('registerUser', () => {
    it('sends the date of birth in the body', async () => {
        fetchMock.mockResolvedValue(
            Response.json(
                {
                    id: 1,
                    email: 'kwame@example.com',
                    profile: { display_name: '', avatar: null },
                    created_at: '2026-12-26T12:00:00Z',
                },
                { status: 201 },
            ),
        );

        expect(await registerUser(null, form('1990-05-01'))).toMatchObject({ success: true });

        const [url, init] = fetchMock.mock.calls[0];
        expect(url).toBe('http://django/api/v1/auth/register/');
        expect(JSON.parse(init.body)).toMatchObject({ date_of_birth: '1990-05-01', username: 'kwame_m' });
    });

    it('counts a new account for the question that led to it, without saying whose it is', async () => {
        const account = { id: 1, email: 'kwame@example.com', profile: { display_name: '', avatar: null }, created_at: '2026-12-26T12:00:00Z' };
        fetchMock.mockImplementation(async () => Response.json(account, { status: 201 }));
        const formData = form('1990-05-01');
        formData.set('question', '20');

        await registerUser(null, formData);

        expect(fetchMock).toHaveBeenCalledTimes(2);
        expect(JSON.parse(fetchMock.mock.calls[0][1].body)).not.toHaveProperty('question');
        const [url, init] = fetchMock.mock.calls[1];
        expect(url).toBe('http://django/api/v1/quizzes/question-of-the-day/events/');
        expect(JSON.parse(init.body)).toEqual({ question_id: 20, event: 'signed_up' });
    });

    it('counts nothing when the account was refused', async () => {
        fetchMock.mockResolvedValue(Response.json({ email: ['Taken.'] }, { status: 400 }));
        const formData = form('1990-05-01');
        formData.set('question', '20');

        await registerUser(null, formData);

        expect(fetchMock).toHaveBeenCalledTimes(1);
    });

    it('does not ask Django about someone under 13', async () => {
        const result = await registerUser(null, form(`${new Date().getFullYear() - 12}-01-01`));

        expect(fetchMock).not.toHaveBeenCalled();
        expect(result).toEqual({
            success: false,
            errors: { dateOfBirth: ['You must be at least 13 to have an account.'] },
        });
    });

    it("shows Django's error on the field", async () => {
        const message = 'You must be at least 13 to have an account.';
        fetchMock.mockResolvedValue(
            Response.json({ detail: 'Validation failed', errors: { date_of_birth: [message] } }, { status: 400 }),
        );

        expect(await registerUser(null, form('1990-05-01'))).toMatchObject({ errors: { dateOfBirth: [message] } });
    });
});

import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => {
    class CredentialsSignin extends Error {
        code = 'credentials';
    }

    return {
        CredentialsSignin,
        signIn: vi.fn(),
        isAuthConfigured: vi.fn(() => true),
        fetchPasskeyLoginOptions: vi.fn(),
    };
});

vi.mock('next-auth', () => ({ CredentialsSignin: mocks.CredentialsSignin }));
vi.mock('@/auth', () => ({ signIn: mocks.signIn, isAuthConfigured: mocks.isAuthConfigured }));
vi.mock('@/lib/auth/django', () => ({ fetchPasskeyLoginOptions: mocks.fetchPasskeyLoginOptions }));

import { getPasskeyLoginOptions, loginWithPasskey, loginWithPassword } from '@/app/login/actions';

function form(values: Record<string, string>): FormData {
    const formData = new FormData();

    for (const [key, value] of Object.entries(values)) {
        formData.set(key, value);
    }

    return formData;
}

function signInError(code: string) {
    const error = new mocks.CredentialsSignin();

    error.code = code;

    return error;
}

describe('login server actions', () => {
    beforeEach(() => {
        mocks.signIn.mockReset().mockResolvedValue('http://localhost:3030/');
        mocks.isAuthConfigured.mockReset().mockReturnValue(true);
        mocks.fetchPasskeyLoginOptions.mockReset();
    });

    it('signs in with a normalised email and returns the safe destination', async () => {
        const result = await loginWithPassword(null, form({ email: ' Kwame@Example.com ', password: 'secret-pass', callbackUrl: '/saved' }));

        expect(mocks.signIn).toHaveBeenCalledWith('credentials', {
            email: 'kwame@example.com',
            password: 'secret-pass',
            redirect: false,
            redirectTo: '/saved',
        });
        expect(result).toEqual({ success: true, redirectTo: '/saved' });
    });

    it('never redirects off-site after login', async () => {
        const result = await loginWithPassword(
            null,
            form({ email: 'kwame@example.com', password: 'secret-pass', callbackUrl: 'https://evil.example' }),
        );

        expect(result).toEqual({ success: true, redirectTo: '/' });
    });

    it('returns field errors without contacting the API when input is invalid', async () => {
        const result = await loginWithPassword(null, form({ email: 'not-an-email', password: '' }));

        expect(mocks.signIn).not.toHaveBeenCalled();
        expect(result).toEqual({
            success: false,
            errors: { email: ['Please enter a valid email address'], password: ['Enter your password'] },
        });
    });

    it.each([
        ['invalid_credentials', /do not match/i],
        ['email_not_verified', /verify your email/i],
        ['rate_limited', /too many attempts/i],
    ])('explains a %s failure', async (code, message) => {
        mocks.signIn.mockRejectedValueOnce(signInError(code));

        const result = await loginWithPassword(null, form({ email: 'kwame@example.com', password: 'wrong' }));

        expect(result).toMatchObject({ success: false, code, error: expect.stringMatching(message) });
    });

    it('treats unexpected sign-in errors as a connection problem', async () => {
        mocks.signIn.mockRejectedValueOnce(new Error('boom'));

        const result = await loginWithPassword(null, form({ email: 'kwame@example.com', password: 'secret-pass' }));

        expect(result).toMatchObject({ success: false, code: 'unavailable' });
    });

    it('reports a configuration error when AUTH_SECRET is missing', async () => {
        mocks.isAuthConfigured.mockReturnValue(false);

        expect(await loginWithPassword(null, form({ email: 'kwame@example.com', password: 'secret-pass' }))).toMatchObject({
            success: false,
            code: 'configuration',
        });
        expect(await getPasskeyLoginOptions()).toMatchObject({ success: false, code: 'configuration' });
        expect(mocks.signIn).not.toHaveBeenCalled();
    });

    it('passes passkey challenge options through to the client', async () => {
        mocks.fetchPasskeyLoginOptions.mockResolvedValueOnce({
            ok: true,
            data: { challengeId: 'abc', options: { challenge: 'AQID' } },
        });

        expect(await getPasskeyLoginOptions()).toEqual({ success: true, challengeId: 'abc', options: { challenge: 'AQID' } });
    });

    it('completes a passkey login through the passkey provider', async () => {
        const result = await loginWithPasskey({ challengeId: 'abc', credential: '{"id":"AQID"}', callbackUrl: '/settings' });

        expect(mocks.signIn).toHaveBeenCalledWith('passkey', {
            challengeId: 'abc',
            credential: '{"id":"AQID"}',
            redirect: false,
            redirectTo: '/settings',
        });
        expect(result).toEqual({ success: true, redirectTo: '/settings' });
    });

    it('explains an unregistered passkey', async () => {
        mocks.signIn.mockRejectedValueOnce(signInError('credential_not_found'));

        const result = await loginWithPasskey({ challengeId: 'abc', credential: '{}' });

        expect(result).toMatchObject({ success: false, code: 'credential_not_found', error: expect.stringMatching(/not registered/i) });
    });
});

// @vitest-environment node
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
    djangoSend: vi.fn(),
    revalidatePath: vi.fn(),
    waitForImage: vi.fn(),
}));

vi.mock('@/lib/api/django-client', () => ({ djangoSend: mocks.djangoSend, djangoGet: vi.fn() }));
vi.mock('@/lib/images/ready', async (original) => ({ ...(await original<object>()), waitForImage: mocks.waitForImage }));
vi.mock('next/cache', () => ({ revalidatePath: mocks.revalidatePath }));

import { removeAvatar, updateProfile, uploadAvatar } from '@/app/account/profile/actions';
import { initialFormState } from '@/lib/forms/form-state';

const UPLOAD = '9aaa7b59-eb8f-47b5-a986-fd3a5fddee33';

function profileForm(overrides: Record<string, string> = {}) {
    const formData = new FormData();
    const values = { display_name: ' Ada ', bio: 'Builder', phone_number: '', date_of_birth: '', ...overrides };

    for (const [key, value] of Object.entries(values)) {
        formData.set(key, value);
    }

    return formData;
}

beforeEach(() => {
    mocks.djangoSend.mockReset();
    mocks.revalidatePath.mockReset();
});

describe('updateProfile', () => {
    it('PATCHes the editable fields, without an empty date of birth, and revalidates', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 200, data: {} });

        const state = await updateProfile(initialFormState, profileForm());

        expect(mocks.djangoSend).toHaveBeenCalledWith(
            'PATCH',
            '/profiles/me/',
            { display_name: 'Ada', bio: 'Builder', phone_number: '' },
            expect.anything(),
        );
        expect(mocks.revalidatePath).toHaveBeenCalledWith('/account/profile');
        expect(state).toEqual({ status: 'success', message: 'Profile saved.' });
    });

    it('sends a first date of birth', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 200, data: {} });

        await updateProfile(initialFormState, profileForm({ date_of_birth: '1990-05-01' }));

        expect(mocks.djangoSend.mock.calls[0][2]).toMatchObject({ date_of_birth: '1990-05-01' });
    });

    it('returns Zod field errors without calling the API', async () => {
        const state = await updateProfile(initialFormState, profileForm({ bio: 'a'.repeat(501), date_of_birth: '3000-01-01' }));

        expect(mocks.djangoSend).not.toHaveBeenCalled();
        expect(state.status).toBe('error');
        expect(state.fieldErrors?.bio?.[0]).toMatch('500 characters');
        expect(state.fieldErrors?.date_of_birth).toEqual(['Date of birth cannot be in the future.']);
    });

    it('maps Django 400 field errors back to the form', async () => {
        mocks.djangoSend.mockResolvedValue({
            ok: false,
            status: 400,
            message: 'Please check the highlighted fields.',
            fieldErrors: { phone_number: ['Ensure this field has no more than 20 characters.'] },
        });

        const state = await updateProfile(initialFormState, profileForm());

        expect(state).toEqual({
            status: 'error',
            message: 'Please check the highlighted fields.',
            fieldErrors: { phone_number: ['Ensure this field has no more than 20 characters.'] },
        });
        expect(mocks.revalidatePath).not.toHaveBeenCalled();
    });

    it('returns the API message when there are no field errors', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: false, status: 503, message: 'The service is unavailable.', fieldErrors: {} });

        expect(await updateProfile(initialFormState, profileForm())).toEqual({
            status: 'error',
            message: 'The service is unavailable.',
        });
    });
});

describe('uploadAvatar', () => {
    beforeEach(() => mocks.waitForImage.mockReset().mockResolvedValue({ ok: true }));

    it('attaches the upload when it is ready', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 200, data: { avatar: 'https://cdn/a.webp', avatar_small: 'https://cdn/s.webp' } });

        expect(await uploadAvatar(UPLOAD)).toEqual({ status: 'success', message: 'Avatar updated.' });
        expect(mocks.waitForImage).toHaveBeenCalledWith(UPLOAD);
        expect(mocks.djangoSend).toHaveBeenCalledExactlyOnceWith('POST', '/profiles/me/avatar/', { upload_id: UPLOAD }, expect.anything());
        expect(mocks.revalidatePath).toHaveBeenCalledWith('/account/profile');
    });

    it.each([
        [{ ok: false, pending: true, message: 'Still.' }, { status: 'error', pending: true, message: 'Still.' }],
        [{ ok: false, pending: false, message: 'Bad.' }, { status: 'error', message: 'Bad.' }],
    ])('attaches nothing before the image is ready', async (ready, state) => {
        mocks.waitForImage.mockResolvedValue(ready);

        expect(await uploadAvatar(UPLOAD)).toEqual(state);
        expect(mocks.djangoSend).not.toHaveBeenCalled();
    });

    it('says what Django refuses', async () => {
        mocks.djangoSend.mockResolvedValueOnce({ ok: false, status: 409, code: 'upload_not_ready', message: 'x', fieldErrors: {} });
        expect(await uploadAvatar(UPLOAD)).toMatchObject({ status: 'error', pending: true });

        mocks.djangoSend.mockResolvedValueOnce({ ok: false, status: 503, message: 'Unavailable.', fieldErrors: {} });
        expect(await uploadAvatar(UPLOAD)).toEqual({ status: 'error', message: 'Unavailable.' });
        expect(mocks.revalidatePath).not.toHaveBeenCalled();
    });
});

describe('removeAvatar', () => {
    it('DELETEs the avatar and revalidates', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 204, data: null });

        const state = await removeAvatar();

        expect(mocks.djangoSend).toHaveBeenCalledWith('DELETE', '/profiles/me/avatar/', null);
        expect(mocks.revalidatePath).toHaveBeenCalledWith('/account/profile');
        expect(state).toEqual({ status: 'success', message: 'Avatar removed.' });
    });

    it('returns the API error', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: false, status: 503, message: 'Unavailable.', fieldErrors: {} });

        expect(await removeAvatar()).toEqual({ status: 'error', message: 'Unavailable.' });
        expect(mocks.revalidatePath).not.toHaveBeenCalled();
    });
});

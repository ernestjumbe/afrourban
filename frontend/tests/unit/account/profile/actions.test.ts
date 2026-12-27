// @vitest-environment node
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
    djangoSend: vi.fn(),
    revalidatePath: vi.fn(),
}));

vi.mock('@/lib/api/django-client', () => ({ djangoSend: mocks.djangoSend, djangoGet: vi.fn() }));
vi.mock('next/cache', () => ({ revalidatePath: mocks.revalidatePath }));

import { removeAvatar, updateProfile, uploadAvatar } from '@/app/account/profile/actions';
import { initialFormState } from '@/lib/forms/form-state';
import { IMAGE_TYPE_MESSAGE } from '@/lib/forms/image-file';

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
    it('rejects an invalid file without calling the API', async () => {
        const formData = new FormData();
        formData.set('avatar', new File(['gif'], 'a.gif', { type: 'image/gif' }));

        const state = await uploadAvatar(formData);

        expect(mocks.djangoSend).not.toHaveBeenCalled();
        expect(state.status).toBe('error');
        expect(state.fieldErrors?.avatar).toEqual([IMAGE_TYPE_MESSAGE]);
    });

    it('rejects a missing file', async () => {
        const state = await uploadAvatar(new FormData());

        expect(mocks.djangoSend).not.toHaveBeenCalled();
        expect(state.fieldErrors?.avatar).toHaveLength(1);
    });

    it('POSTs the image as multipart FormData under "avatar"', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 200, data: { avatar: 'https://cdn/a.png' } });
        const file = new File(['png'], 'a.png', { type: 'image/png' });
        const formData = new FormData();
        formData.set('avatar', file);

        const state = await uploadAvatar(formData);

        const [method, path, body] = mocks.djangoSend.mock.calls[0];
        expect(method).toBe('POST');
        expect(path).toBe('/profiles/me/avatar/');
        expect(body).toBeInstanceOf(FormData);
        expect((body as FormData).get('avatar')).toBeInstanceOf(File);
        expect(((body as FormData).get('avatar') as File).name).toBe('a.png');
        expect(mocks.revalidatePath).toHaveBeenCalledWith('/account/profile');
        expect(state.status).toBe('success');
    });

    it('surfaces Django avatar errors', async () => {
        mocks.djangoSend.mockResolvedValue({
            ok: false,
            status: 400,
            message: 'Please check the highlighted fields.',
            fieldErrors: { avatar: ['File size exceeds 5MB limit.'] },
        });
        const formData = new FormData();
        formData.set('avatar', new File(['png'], 'a.png', { type: 'image/png' }));

        const state = await uploadAvatar(formData);

        expect(state.fieldErrors).toEqual({ avatar: ['File size exceeds 5MB limit.'] });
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

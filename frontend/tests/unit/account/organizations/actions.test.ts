// @vitest-environment node
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
    auth: vi.fn(),
    djangoGet: vi.fn(),
    djangoSend: vi.fn(),
    revalidatePath: vi.fn(),
    redirect: vi.fn((url: string) => {
        throw new Error(`NEXT_REDIRECT ${url}`);
    }),
}));

vi.mock('@/auth', () => ({ auth: mocks.auth }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: mocks.djangoGet, djangoSend: mocks.djangoSend }));
vi.mock('next/cache', () => ({ revalidatePath: mocks.revalidatePath }));
vi.mock('next/navigation', () => ({ redirect: mocks.redirect }));

import {
    createOrganization,
    removeCover,
    searchPlaces,
    updateOrganization,
    uploadLogo,
} from '@/app/account/organizations/actions';
import type { OrganizationFormState } from '@/app/account/organizations/_lib/types';

const idle: OrganizationFormState = { status: 'idle' };

function organization(overrides: Record<string, unknown> = {}) {
    return {
        id: 12,
        owner_id: 7,
        name: 'Kente Cuts',
        description: 'Fades and braids.',
        organization_type: 'barber',
        is_online_only: false,
        physical_address: '1 High Street',
        logo_url: null,
        cover_image_url: null,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
        ...overrides,
    };
}

function formData(fields: Record<string, string>): FormData {
    const data = new FormData();

    for (const [key, value] of Object.entries(fields)) {
        data.append(key, value);
    }

    return data;
}

const validFields = {
    name: 'Kente Cuts',
    description: 'Fades and braids.',
    organization_type: 'barber',
    place_id: '4',
    physical_address: '1 High Street',
};

describe('organization actions', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        mocks.auth.mockResolvedValue({ user: { id: '7' } });
        mocks.djangoGet.mockResolvedValue({ ok: true, status: 200, data: organization() });
    });

    it('creates an organization and redirects to its edit page', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 201, data: organization({ id: 31 }) });

        await expect(createOrganization(idle, formData({ ...validFields, is_online_only: 'on' }))).rejects.toThrow(
            'NEXT_REDIRECT /account/organizations/31/edit?created=1',
        );

        expect(mocks.djangoSend).toHaveBeenCalledWith(
            'POST',
            '/organizations/',
            {
                name: 'Kente Cuts',
                description: 'Fades and braids.',
                organization_type: 'barber',
                is_online_only: true,
                place_id: null,
                physical_address: null,
                website_url: null,
                contact_email: null,
                contact_phone: null,
            },
            expect.anything(),
        );
        expect(mocks.revalidatePath).toHaveBeenCalledWith('/account/organizations');
    });

    it('shows a Django duplicate-name error on the name field', async () => {
        const message = 'You already have an organization with this name.';
        mocks.djangoSend.mockResolvedValue({
            ok: false,
            status: 400,
            fieldErrors: { name: [message] },
            message: 'Please check the highlighted fields.',
        });

        const state = await createOrganization(idle, formData(validFields));

        expect(state.status).toBe('error');
        expect(state.fieldErrors?.name).toEqual([message]);
        expect(state.values?.name).toBe('Kente Cuts');
        expect(mocks.redirect).not.toHaveBeenCalled();
    });

    it('keeps the chosen town after an error', async () => {
        const state = await createOrganization(
            idle,
            formData({ ...validFields, name: '', place_label: 'Leeds, England, United Kingdom' }),
        );

        expect(state.values).toMatchObject({ place_id: '4', place_label: 'Leeds, England, United Kingdom' });
    });

    it('looks up towns and names them in full', async () => {
        const place = { id: 4, name: 'Leeds', region: 'England', country: 'United Kingdom' };
        mocks.djangoGet.mockResolvedValue({ ok: true, status: 200, data: { results: [place] } });

        expect(await searchPlaces(' Leeds & ')).toEqual({ ok: true, places: [{ id: 4, label: 'Leeds, England, United Kingdom' }] });
        expect(mocks.djangoGet).toHaveBeenCalledWith('/places/?search=Leeds+%26', expect.anything());
    });

    it('does not ask Django for text that cannot match, and reports a failure', async () => {
        for (const text of ['L ', 'x'.repeat(101), null as unknown as string]) {
            expect(await searchPlaces(text)).toEqual({ ok: true, places: [] });
        }

        expect(mocks.djangoGet).not.toHaveBeenCalled();
        mocks.djangoGet.mockResolvedValue({ ok: false, status: 503, fieldErrors: {}, message: '' });
        expect(await searchPlaces('Leeds')).toEqual({ ok: false });
    });

    it('returns field errors without calling Django when input is invalid', async () => {
        const state = await createOrganization(idle, formData({ ...validFields, physical_address: '' }));

        expect(state.fieldErrors?.physical_address).toBeDefined();
        expect(mocks.djangoSend).not.toHaveBeenCalled();
    });

    it('updates an owned organization with PATCH', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 200, data: organization() });

        const state = await updateOrganization(12, idle, formData(validFields));

        expect(state.status).toBe('success');
        expect(mocks.djangoSend).toHaveBeenCalledWith(
            'PATCH',
            '/organizations/12/',
            expect.objectContaining({ name: 'Kente Cuts', is_online_only: false, place_id: 4, physical_address: '1 High Street' }),
            expect.anything(),
        );
        expect(mocks.revalidatePath).toHaveBeenCalledWith('/account/organizations/12/edit');
    });

    it('rejects an update from a non-owner without calling PATCH, even for staff', async () => {
        mocks.auth.mockResolvedValue({ user: { id: '8', isStaff: true } });

        const state = await updateOrganization(12, idle, formData(validFields));

        expect(state.status).toBe('error');
        expect(mocks.djangoSend).not.toHaveBeenCalled();
    });

    it('rejects an invalid organization id', async () => {
        const state = await updateOrganization(-3, idle, formData(validFields));

        expect(state.status).toBe('error');
        expect(mocks.djangoGet).not.toHaveBeenCalled();
    });

    it('rejects an invalid logo file before calling Django', async () => {
        const data = new FormData();
        data.append('logo', new File(['gif'], 'logo.gif', { type: 'image/gif' }));

        const state = await uploadLogo(12, data);

        expect(state.status).toBe('error');
        expect(state.fieldErrors?.logo).toEqual(['Use a JPEG, PNG or WebP image.']);
        expect(mocks.djangoSend).not.toHaveBeenCalled();
    });

    it('uploads a valid logo as multipart under the logo key', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 200, data: { asset_url: 'x', message: 'ok' } });
        const data = new FormData();
        data.append('logo', new File(['png'], 'logo.png', { type: 'image/png' }));

        const state = await uploadLogo(12, data);

        expect(state.status).toBe('success');
        const [method, path, body] = mocks.djangoSend.mock.calls[0];
        expect([method, path]).toEqual(['POST', '/organizations/12/logo/']);
        expect((body as FormData).get('logo')).toBeInstanceOf(File);
    });

    it('removes the cover with DELETE', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 204, data: null });

        const state = await removeCover(12);

        expect(state.status).toBe('success');
        expect(mocks.djangoSend).toHaveBeenCalledWith('DELETE', '/organizations/12/cover/', null);
        expect(mocks.revalidatePath).toHaveBeenCalledWith('/account/organizations/12/edit');
    });
});

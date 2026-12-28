// @vitest-environment node
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({ waitForImage: vi.fn(),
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
vi.mock('@/lib/images/ready', async (original) => ({ ...(await original<object>()), waitForImage: mocks.waitForImage }));
vi.mock('next/cache', () => ({ revalidatePath: mocks.revalidatePath }));
vi.mock('next/navigation', () => ({ redirect: mocks.redirect }));

import {
    createOrganization,
    removeCover,
    updateOrganization,
    uploadCover,
    uploadLogo,
} from '@/app/account/organizations/actions';
import type { OrganizationFormState } from '@/app/account/organizations/_lib/types';

const UPLOAD = '9aaa7b59-eb8f-47b5-a986-fd3a5fddee33';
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
    address_street: '1 High Street',
    address_postcode: 'LS1 4AP',
    latitude: '53.8',
    longitude: '-1.55',
};

describe('organization actions', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        mocks.auth.mockResolvedValue({ user: { id: '7' } });
        mocks.waitForImage.mockResolvedValue({ ok: true });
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
                address_street: null,
                address_postcode: null,
                latitude: null,
                longitude: null,
                website_url: null,
                contact_email: null,
                contact_phone: null,
            },
            expect.anything(),
        );
        expect(mocks.revalidatePath).toHaveBeenCalledWith('/account/organizations');
    });

    it('shows a Django duplicate-name error on the name field', async () => {
        const message = 'You already have a business with this name.';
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

    it('shows an error about the whole address on the street', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: false, status: 400, fieldErrors: { physical_address: ['Too long.'] }, message: 'Check.' });

        const state = await createOrganization(idle, formData(validFields));

        expect(state.fieldErrors).toEqual({ address_street: ['Too long.'] });
        expect(state.values).toMatchObject({ address_street: '1 High Street', address_postcode: 'LS1 4AP', latitude: '53.8', longitude: '-1.55' });
    });

    it('keeps the chosen town after an error', async () => {
        const state = await createOrganization(
            idle,
            formData({ ...validFields, name: '', place_label: 'Leeds, England, United Kingdom' }),
        );

        expect(state.values).toMatchObject({ place_id: '4', place_label: 'Leeds, England, United Kingdom' });
    });

    it('returns field errors without calling Django when input is invalid', async () => {
        const state = await createOrganization(idle, formData({ ...validFields, address_street: '' }));

        expect(state.fieldErrors?.address_street).toBeDefined();
        expect(mocks.djangoSend).not.toHaveBeenCalled();
    });

    it('updates an owned organization with PATCH', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 200, data: organization() });

        const state = await updateOrganization(12, idle, formData(validFields));

        expect(state.status).toBe('success');
        expect(mocks.djangoSend).toHaveBeenCalledWith(
            'PATCH',
            '/organizations/12/',
            expect.objectContaining({ name: 'Kente Cuts', is_online_only: false, place_id: 4, address_street: '1 High Street', address_postcode: 'LS1 4AP', latitude: 53.8, longitude: -1.55 }),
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

    it('attaches an upload as the logo or the cover', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 200, data: { asset_url: 'x', message: 'ok' } });

        expect(await uploadLogo(12, UPLOAD)).toEqual({ status: 'success', message: 'Logo updated.' });
        expect(await uploadCover(12, UPLOAD)).toEqual({ status: 'success', message: 'Cover image updated.' });
        expect(mocks.djangoSend.mock.calls.map((call) => call.slice(0, 3))).toEqual([
            ['POST', '/organizations/12/logo/', { upload_id: UPLOAD }],
            ['POST', '/organizations/12/cover/', { upload_id: UPLOAD }],
        ]);
    });

    it('attaches nothing before the image is ready, or for somebody else', async () => {
        mocks.waitForImage.mockResolvedValue({ ok: false, pending: true, message: 'Still.' });
        expect(await uploadLogo(12, UPLOAD)).toEqual({ status: 'error', pending: true, message: 'Still.' });

        mocks.waitForImage.mockClear();
        mocks.auth.mockResolvedValue({ user: { id: '8' } });
        expect((await uploadLogo(12, UPLOAD)).status).toBe('error');
        expect(mocks.waitForImage).not.toHaveBeenCalled();
        expect(mocks.djangoSend).not.toHaveBeenCalled();
    });

    it('removes the cover with DELETE', async () => {
        mocks.djangoSend.mockResolvedValue({ ok: true, status: 204, data: null });

        const state = await removeCover(12);

        expect(state.status).toBe('success');
        expect(mocks.djangoSend).toHaveBeenCalledWith('DELETE', '/organizations/12/cover/', null);
        expect(mocks.revalidatePath).toHaveBeenCalledWith('/account/organizations/12/edit');
    });
});

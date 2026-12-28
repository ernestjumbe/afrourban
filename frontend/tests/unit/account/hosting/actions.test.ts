// @vitest-environment node
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({ waitForImage: vi.fn(),
    djangoGet: vi.fn(),
    djangoSend: vi.fn(),
    revalidatePath: vi.fn(),
    redirect: vi.fn((url: string) => {
        throw new Error(`NEXT_REDIRECT ${url}`);
    }),
}));

vi.mock('@/lib/api/django-client', () => ({ djangoGet: mocks.djangoGet, djangoSend: mocks.djangoSend }));
vi.mock('@/lib/images/ready', async (original) => ({ ...(await original<object>()), waitForImage: mocks.waitForImage }));
vi.mock('next/cache', () => ({ revalidatePath: mocks.revalidatePath }));
vi.mock('next/navigation', () => ({ redirect: mocks.redirect }));

import { createEvent, removeCover, updateEvent, uploadCover } from '@/app/account/hosting/actions';
import { eventFormValues, type EventFormState, type EventFormValues } from '@/app/account/hosting/_lib/schemas';
import type { EventItem } from '@/app/events/_lib/schemas';

import { event, onlineEvent, values } from './fixtures';

const idle: EventFormState = { status: 'idle' };
const ok = (data: unknown) => ({ ok: true, status: 200, data });
const failed = (status: number, fieldErrors = {}, message = 'Please check the highlighted fields.') => ({ ok: false, status, fieldErrors, message });

function form(fields: Partial<EventFormValues>): FormData {
    const data = new FormData();
    Object.entries(fields).forEach(([name, value]) => data.append(name, value));

    return data;
}

const sentBody = () => mocks.djangoSend.mock.calls[0]![2];
const UPLOAD = '9aaa7b59-eb8f-47b5-a986-fd3a5fddee33';

beforeEach(() => {
    vi.clearAllMocks();
    mocks.djangoGet.mockResolvedValue(ok(event));
    mocks.djangoSend.mockResolvedValue(ok(event));
    mocks.waitForImage.mockResolvedValue({ ok: true });
});

describe('createEvent', () => {
    it('creates the event and opens its edit page', async () => {
        await expect(createEvent(idle, form(values({ host: '5' })))).rejects.toThrow('NEXT_REDIRECT /account/hosting/12/edit?created=1');

        expect(mocks.djangoSend).toHaveBeenCalledWith(
            'POST',
            '/events/',
            expect.objectContaining({ organization_id: 5, start_local: '2027-01-10T18:00', end_local: '2027-01-10T23:00' }),
            expect.anything(),
        );
        expect(mocks.revalidatePath).toHaveBeenCalledWith('/account/hosting');
    });

    it('is the event of the person without a host', async () => {
        await expect(createEvent(idle, form(values()))).rejects.toThrow('NEXT_REDIRECT');

        expect(sentBody().organization_id).toBeNull();
    });

    it('never makes it a personal event when the host cannot be read', async () => {
        const state = await createEvent(idle, form(values({ host: 'x' })));

        expect(Object.keys(state.fieldErrors ?? {})).toEqual(['host']);
        expect(mocks.djangoSend).not.toHaveBeenCalled();
    });

    it('sends nothing when a field is wrong, and keeps what was entered', async () => {
        const entered = values({ title: '' });
        const state = await createEvent(idle, form(entered));

        expect(state).toMatchObject({ status: 'error', fieldErrors: { title: ['Enter a title.'] }, values: entered });
        expect(mocks.djangoSend).not.toHaveBeenCalled();
    });

    it('puts the errors of Django under the fields', async () => {
        mocks.djangoSend.mockResolvedValue(failed(400, { start_local: ['This time does not exist on that day.'] }));
        const state = await createEvent(idle, form(values()));

        expect(state.fieldErrors).toEqual({ start_local: ['This time does not exist on that day.'] });
        expect(state.values).toEqual(values());
    });

    it('says an error that has no field in the message', async () => {
        mocks.djangoSend.mockResolvedValue(failed(400, { latitude_and_more: ['Something odd.'] }));

        expect((await createEvent(idle, form(values()))).message).toBe('Something odd.');
    });

    it('explains a business of somebody else', async () => {
        mocks.djangoSend.mockResolvedValue(failed(403));

        expect((await createEvent(idle, form(values({ host: '5' })))).fieldErrors).toEqual({
            host: ['You can only host for yourself or for a Brand Space you own.'],
        });
    });
});

describe('updateEvent', () => {
    const update = (saved: EventItem, changes: Partial<EventFormValues>) => {
        mocks.djangoGet.mockResolvedValue(ok(saved));

        return updateEvent(12, idle, form({ ...eventFormValues(saved), ...changes }));
    };

    it('sends the new title, and nothing that would look like another change', async () => {
        const state = await update(event, { title: 'Highlife Night' });

        expect(state).toMatchObject({ status: 'success', message: 'Event saved.', values: { title: 'Highlife Night' } });
        expect(mocks.djangoSend).toHaveBeenCalledWith('PATCH', '/events/12/', expect.anything(), expect.anything());
        expect(sentBody()).toMatchObject({ title: 'Highlife Night', location: { place_id: 3, state: 'Lagos State', latitude: 6.449 } });
        // The exact moments stay, also those of a time that occurs twice.
        expect(sentBody()).not.toHaveProperty('start_local');
        // It cannot change, and Django refuses it.
        expect(sentBody()).not.toHaveProperty('organization_id');
        expect(mocks.revalidatePath.mock.calls.flat()).toEqual(['/account/hosting', '/account/hosting/12/edit', '/events/12']);
    });

    it('sends both times when one changes', async () => {
        await update(event, { end_local: '2027-01-11T01:00' });

        expect(sentBody()).toMatchObject({ start_local: '2027-01-10T18:00', end_local: '2027-01-11T01:00' });
    });

    it('keeps the clock time when the event moves to another town', async () => {
        await update(event, { place_id: '1' });

        expect(sentBody()).toMatchObject({ start_local: '2027-01-10T18:00', end_local: '2027-01-10T23:00' });
        // That of the new town, which Django knows.
        expect(sentBody().location).not.toHaveProperty('state');
    });

    it('keeps the clock time when an online event gets another time zone', async () => {
        await update(onlineEvent, { title: 'Same zone' });
        expect(sentBody()).not.toHaveProperty('start_local');

        mocks.djangoSend.mockClear();
        await update(onlineEvent, { timezone: 'Africa/Lagos' });
        expect(sentBody()).toMatchObject({ timezone: 'Africa/Lagos', start_local: '2027-07-10T18:00' });
    });

    it('sends the times when an event at a place becomes an online one', async () => {
        await update(event, { location_type: 'web', web_url: 'example.com' });

        expect(sentBody()).toMatchObject({ timezone: 'Africa/Lagos', start_local: '2027-01-10T18:00', location: { type: 'web' } });
    });
});

describe('an event of somebody else', () => {
    it.each([
        ['updateEvent', () => updateEvent(12, idle, form(values()))],
        ['uploadCover', () => uploadCover(12, UPLOAD)],
        ['removeCover', () => removeCover(12)],
    ])('is never changed by %s, also not by staff', async (_name, action) => {
        mocks.djangoGet.mockResolvedValue(ok({ ...event, is_mine: false }));

        expect(await action()).toMatchObject({ status: 'error', message: 'Only the host can change this event.' });

        mocks.djangoGet.mockResolvedValue(failed(404));
        expect(await action()).toMatchObject({ status: 'error', message: 'This event could not be found.' });
        expect(mocks.djangoSend).not.toHaveBeenCalled();
    });
});

describe('cover image', () => {
    it('uploads and removes it', async () => {
        expect(await uploadCover(12, UPLOAD)).toEqual({ status: 'success', message: 'Cover image updated.' });
        expect(mocks.djangoSend.mock.calls[0]!.slice(0, 2)).toEqual(['POST', '/events/12/cover/']);
        expect(sentBody()).toEqual({ upload_id: UPLOAD });

        expect(await removeCover(12)).toEqual({ status: 'success', message: 'Cover image removed.' });
        expect(mocks.djangoSend.mock.calls[1]!.slice(0, 2)).toEqual(['DELETE', '/events/12/cover/']);
        expect(mocks.revalidatePath).toHaveBeenCalledWith('/events/12');
    });

    it('attaches nothing while the image is still being prepared', async () => {
        mocks.waitForImage.mockResolvedValue({ ok: false, pending: true, message: 'Still.' });

        expect(await uploadCover(12, UPLOAD)).toEqual({ status: 'error', pending: true, message: 'Still.' });
        expect(mocks.djangoSend).not.toHaveBeenCalled();
    });
});

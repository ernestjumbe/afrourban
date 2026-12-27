// @vitest-environment node
import { beforeEach, describe, expect, it, vi } from 'vitest';

import * as actions from '@/app/members/actions';
import { updatePrivacy } from '@/app/account/privacy/actions';
import { djangoSend } from '@/lib/api/django-client';
import { resetRuntimeConfigForTests } from '@/lib/env';
import { initialFormState } from '@/lib/forms/form-state';
import { parseUsername } from '@/lib/members/paths';
import { MemberSummarySchema } from '@/lib/members/schemas';

import { failed, member, ok, privacy } from './fixtures';

vi.mock('next/cache', () => ({ revalidatePath: vi.fn() }));
vi.mock('@/lib/api/django-client', () => ({ djangoSend: vi.fn() }));

beforeEach(() => {
    vi.mocked(djangoSend).mockReset().mockResolvedValue(ok(null));
});

const lastCall = () => vi.mocked(djangoSend).mock.calls[0]!.slice(0, 3);

describe('member actions', () => {
    it.each([
        [actions.blockAction, 'POST', '/members/amara/block/'],
        [actions.unblockAction, 'DELETE', '/members/amara/block/'],
        [actions.acceptAction, 'POST', '/members/me/requests/amara/accept/'],
        [actions.declineAction, 'POST', '/members/me/requests/amara/decline/'],
        [actions.removeFollowerAction, 'DELETE', '/members/me/followers/amara/'],
    ] as const)('%o', async (action, method, path) => {
        expect(await action('amara')).toEqual({ ok: true });
        expect(lastCall()).toEqual([method, path, null]);
    });

    it('give the follow state Django answers with', async () => {
        vi.mocked(djangoSend).mockResolvedValue(ok({ follow_state: 'requested' }));

        expect(await actions.followAction('amara')).toEqual({ ok: true, followState: 'requested' });
        expect(lastCall()).toEqual(['POST', '/members/amara/follow/', null]);
    });

    it('say in words that someone is gone', async () => {
        vi.mocked(djangoSend).mockResolvedValue(failed(404));

        expect(await actions.unfollowAction('amara')).toEqual({ ok: false, message: 'This member is not here any more.' });
    });

    it.each(['', '..', 'a/b', 7 as unknown as string])('never put %o in an API path', async (username) => {
        for (const action of [actions.followAction, actions.blockAction, actions.acceptAction]) {
            expect((await action(username)).ok).toBe(false);
        }

        expect((await actions.reportAction(username, { reason: 'name', note: '' })).ok).toBe(false);
        expect(djangoSend).not.toHaveBeenCalled();
    });

    it('check a report before sending it', async () => {
        expect((await actions.reportAction('amara', { reason: '', note: '' })).ok).toBe(false);
        expect((await actions.reportAction('amara', { reason: 'bio', note: 'x'.repeat(501) })).ok).toBe(false);
        expect(djangoSend).not.toHaveBeenCalled();
        expect(await actions.reportAction('amara', { reason: 'bio', note: ' Rude ' })).toEqual({ ok: true });
        expect(lastCall()).toEqual(['POST', '/members/amara/report/', { reason: 'bio', note: 'Rude' }]);
    });
});

describe('updatePrivacy', () => {
    const form = (...on: string[]) => {
        const data = new FormData();
        on.forEach((name) => data.set(name, 'on'));

        return data;
    };

    it('sends all five settings', async () => {
        vi.mocked(djangoSend).mockResolvedValue(ok(privacy({ is_private: true })));

        expect(await updatePrivacy(initialFormState, form('is_private', 'show_followers'))).toEqual({ status: 'success', message: 'Saved. Your profile is private.' });
        expect(lastCall()).toEqual([
            'PATCH',
            '/members/me/privacy/',
            { is_private: true, show_solo_quizzes: false, show_group_quizzes: false, show_following: false, show_followers: true },
        ]);
    });

    it('leaves the switch out when it is locked', async () => {
        await updatePrivacy(initialFormState, form('is_locked')).catch(() => undefined);

        expect(lastCall()[2]).not.toHaveProperty('is_private');
    });
});

it('usernames in addresses are decoded, and bad ones refused', () => {
    expect(parseUsername('Amara_1')).toBe('Amara_1');
    expect(['%', '.', '..', '', 'a%2Fb'].map(parseUsername)).toEqual([null, null, null, null, null]);
});

it('pictures from Django go through the media proxy', () => {
    vi.stubEnv('NODE_ENV', 'test');
    vi.stubEnv('FRONTEND_PORT', '3030');
    vi.stubEnv('SITE_URL', 'http://localhost:3030');
    vi.stubEnv('API_URL', 'http://backend:8000/api/v1');
    resetRuntimeConfigForTests();

    expect(MemberSummarySchema.parse(member({ avatar: 'http://backend:8000/media/a.png' })).avatar).toBe('/media/a.png');
});

import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { blockAction, reportAction } from '@/app/members/actions';
import FollowersPage from '@/app/members/[username]/followers/page';
import FollowingPage from '@/app/members/[username]/following/page';
import MemberPage from '@/app/members/[username]/page';
import QuizzesPage from '@/app/members/[username]/quizzes/page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import type { MemberProfile } from '@/lib/members/schemas';

import { failed, listOf, member, ok, profile, quizRow } from './fixtures';

const push = vi.hoisted(() => vi.fn());

vi.mock('@/lib/api/access-token', () => ({ readAccessToken: vi.fn() }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn(), djangoSend: vi.fn() }));
vi.mock('@/app/members/actions', () => ({ blockAction: vi.fn(), reportAction: vi.fn(), followAction: vi.fn(), unfollowAction: vi.fn() }));
vi.mock('next/navigation', () => ({
    notFound: () => {
        throw new Error('not found');
    },
    useRouter: () => ({ push, refresh: vi.fn() }),
}));

const props = (username = 'amara', query: Record<string, string> = {}) => ({
    params: Promise.resolve({ username }),
    searchParams: Promise.resolve(query),
});

async function open(changes: Partial<MemberProfile> = {}) {
    vi.mocked(djangoGet).mockResolvedValue(ok(profile(changes)));

    return render(await MemberPage(props()));
}

const solo = { count: 6, results: [quizRow()] };
const group = { count: 1, results: [quizRow({ quiz_id: 9, title: 'Capitals', best_place: 1, best_place_of: 4 })] };
const nobody = { count: 0, results: [] };

beforeEach(() => {
    vi.mocked(readAccessToken).mockResolvedValue('token');
    vi.mocked(djangoGet).mockReset();
    push.mockReset();
});

const allPages = [
    ['', MemberPage],
    ['/quizzes?kind=solo', QuizzesPage],
    ['/following', FollowingPage],
    ['/followers', FollowersPage],
] as const;

describe.each(allPages)('/members/[username]%s', (path, Page) => {
    it('asks signed-out visitors to log in, without asking Django', async () => {
        vi.mocked(readAccessToken).mockResolvedValue(null);

        render(await Page(props()));

        expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Log in to see this profile');
        expect(screen.getByRole('link', { name: 'Log in' })).toHaveAttribute('href', `/login?callbackUrl=${encodeURIComponent(`/members/amara${path}`)}`);
        expect(djangoGet).not.toHaveBeenCalled();
    });

    it('is the 404 page for an unknown name or a hidden list', async () => {
        vi.mocked(djangoGet).mockResolvedValue(failed(404));

        await expect(Page(props())).rejects.toThrow('not found');
        await expect(Page(props('..'))).rejects.toThrow('not found');
    });
});

describe('a profile', () => {
    it('of a public member shows what is on, and nothing about what is off', async () => {
        await open({ bio: 'I like highlife.', solo_quizzes: solo, group_quizzes: group, followers: nobody });

        expect(screen.getByRole('heading', { level: 1, name: 'Amara Okafor' })).toBeInTheDocument();
        expect(screen.getByText('amara')).toBeInTheDocument();
        expect(screen.getByText('I like highlife.')).toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Follow Amara Okafor' })).toHaveClass('btn', { exact: true });
        expect(screen.getByText('Best: 8 of 10 right. Last played 26 December 2026')).toBeInTheDocument();
        expect(screen.getByText(/^Best: 8 of 10 right\. Best place: 1st of 4 players\./)).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Highlife legends' })).toHaveAttribute('href', '/quizzes/4');
        expect(screen.getByRole('link', { name: 'See all 6 in Quizzes played alone' })).toHaveAttribute('href', '/members/amara/quizzes?kind=solo');
        expect(within(screen.getByRole('region', { name: 'Followers' })).getByText('Nobody to show here yet.')).toBeInTheDocument();
        expect(screen.queryByRole('region', { name: 'Following' })).not.toBeInTheDocument();
        expect(screen.queryByText('Only you see this.')).not.toBeInTheDocument();
        expect(screen.queryByRole('link', { name: 'Edit profile' })).not.toBeInTheDocument();
    });

    it.each([
        [{}, 'Amara Okafor has not chosen to show anything yet.'],
        [{ is_private: true, follow_state: 'following' }, 'Amara Okafor has not chosen to show anything yet.'],
        [{ is_private: true }, 'This profile is private. Ask to follow to see more.'],
        [{ is_private: true, follow_state: 'requested' }, 'This profile is private. You see more when your request is accepted.'],
        [{ is_private: true, follow_state: null }, 'This profile is private.'],
    ] as [Partial<MemberProfile>, string][])('with nothing to see: %o', async (changes, text) => {
        await open(changes);

        expect(screen.getByText(text)).toBeInTheDocument();
    });

    it('of an approved follower shows the parts of a private member', async () => {
        await open({ is_private: true, follow_state: 'following', following: { count: 1, results: [member({ username: 'kofi', name: 'kofi' })] } });

        expect(screen.getByText('amara, Private profile')).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'kofi' })).toHaveAttribute('href', '/members/kofi');
        // The username is not repeated when it is also the name.
        expect(screen.queryByText('kofi', { selector: '.member-row__username' })).not.toBeInTheDocument();
    });

    it('of oneself marks what others do not see, and offers to change it', async () => {
        const settings = { show_solo_quizzes: true, show_group_quizzes: false, show_following: false, show_followers: false };
        await open({ follow_state: 'self', settings, solo_quizzes: nobody, group_quizzes: nobody, following: nobody, followers: nobody });

        expect(screen.getByRole('link', { name: 'Edit profile' })).toHaveAttribute('href', '/account/profile');
        expect(screen.getByRole('link', { name: 'Choose what people see' })).toHaveAttribute('href', '/account/privacy');
        expect(screen.getByRole('button', { name: 'Copy link' })).toBeInTheDocument();
        expect(screen.getAllByText('Only you see this.')).toHaveLength(3);
        expect(within(screen.getByRole('region', { name: 'Quizzes played alone' })).getByText('No quizzes yet.')).toBeInTheDocument();
        expect(screen.queryByText(/^More/)).not.toBeInTheDocument();
        expect(screen.queryByText(/Nobody else sees/)).not.toBeInTheDocument();
    });

    it('of oneself with everything off points to the settings', async () => {
        const settings = { show_solo_quizzes: false, show_group_quizzes: false, show_following: false, show_followers: false };
        await open({ follow_state: 'self', settings, solo_quizzes: nobody, group_quizzes: nobody, following: nobody, followers: nobody });

        expect(screen.getByText(/Nobody else sees the parts below yet/)).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Turn on what you want to show' })).toHaveAttribute('href', '/account/privacy');
    });

    it('says when it cannot be loaded', async () => {
        vi.mocked(djangoGet).mockResolvedValue(failed(503, undefined, 'The service is unavailable.'));
        render(await MemberPage(props()));

        expect(screen.getByRole('alert')).toHaveTextContent('The service is unavailable.');
    });

    it('can be blocked, after saying what that does', async () => {
        vi.mocked(blockAction).mockResolvedValue({ ok: true });
        await open();

        await userEvent.click(screen.getByText(/^More/));
        expect(screen.getByText(/You can still meet in a game/)).toBeInTheDocument();
        await userEvent.click(screen.getByRole('button', { name: 'Block Amara Okafor' }));

        expect(blockAction).toHaveBeenCalledWith('amara');
        expect(push).toHaveBeenCalledWith('/account/privacy#blocked');
    });

    it('can be reported, by staff too', async () => {
        vi.mocked(reportAction).mockResolvedValue({ ok: true });
        await open({ follow_state: null });

        await userEvent.click(screen.getByText(/^More/));
        expect(screen.queryByRole('button', { name: /^Block/ })).not.toBeInTheDocument();
        await userEvent.click(screen.getByRole('radio', { name: 'The bio' }));
        await userEvent.type(screen.getByRole('textbox'), 'Rude');
        await userEvent.click(screen.getByRole('button', { name: 'Report' }));

        expect(reportAction).toHaveBeenCalledWith('amara', { reason: 'bio', note: 'Rude' });
        expect(await screen.findByRole('status')).toHaveTextContent('Thank you.');
    });
});

describe('the lists of a profile', () => {
    it('show quizzes of one kind, and keep it in the page links', async () => {
        vi.mocked(djangoGet).mockResolvedValue(ok({ ...listOf([quizRow()], 30), next: 'x' }));
        render(await QuizzesPage(props('amara', { kind: 'together' })));

        expect(vi.mocked(djangoGet).mock.calls[0]![0]).toBe('/members/amara/quizzes/?kind=together&page=1');
        expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Quizzes played with others');
        expect(screen.getByRole('link', { name: 'Next' })).toHaveAttribute('href', '/members/amara/quizzes?kind=together&page=2');
        expect(screen.getByRole('link', { name: 'Back to the profile' })).toHaveAttribute('href', '/members/amara');
    });

    it('count an unknown kind as solo', async () => {
        vi.mocked(djangoGet).mockResolvedValue(ok(listOf([])));
        render(await QuizzesPage(props('amara', { kind: 'x' })));

        expect(vi.mocked(djangoGet).mock.calls[0]![0]).toContain('kind=solo');
        expect(screen.getByText('No quizzes yet.')).toBeInTheDocument();
    });

    it('show people with a follow button each', async () => {
        vi.mocked(djangoGet).mockResolvedValue(ok(listOf([member(), member({ username: 'me1', name: 'Me', follow_state: 'self' })])));
        render(await FollowersPage(props('kofi')));

        expect(screen.getByText('People who follow kofi.')).toBeInTheDocument();
        expect(screen.getAllByRole('listitem')).toHaveLength(2);
        expect(screen.getAllByRole('button')).toHaveLength(1);
    });
});

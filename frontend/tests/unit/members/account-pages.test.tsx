import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { AccountNav } from '@/app/account/_components/AccountNav';
import FollowersPage from '@/app/account/followers/page';
import PrivacyPage from '@/app/account/privacy/page';
import { updatePrivacy } from '@/app/account/privacy/actions';
import { acceptAction, blockAction, declineAction, removeFollowerAction, unblockAction } from '@/app/members/actions';
import { djangoGet } from '@/lib/api/django-client';
import type { Privacy } from '@/lib/members/schemas';

import { failed, listOf, member, ok, privacy } from './fixtures';

vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn(), djangoSend: vi.fn() }));
vi.mock('@/app/account/privacy/actions', () => ({ updatePrivacy: vi.fn() }));
vi.mock('@/app/members/actions', () => ({
    acceptAction: vi.fn(),
    blockAction: vi.fn(),
    declineAction: vi.fn(),
    followAction: vi.fn(),
    removeFollowerAction: vi.fn(),
    unblockAction: vi.fn(),
    unfollowAction: vi.fn(),
}));
vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn() }), usePathname: () => '/account/profile' }));

/** Answer each path that starts with a key. Anything else is an empty list. */
function api(answers: Record<string, ReturnType<typeof ok> | ReturnType<typeof failed>>) {
    vi.mocked(djangoGet).mockImplementation(async (path: string) => {
        const key = Object.keys(answers).find((start) => path.startsWith(start));

        return key ? answers[key]! : ok(listOf([]));
    });
}

beforeEach(() => {
    vi.mocked(djangoGet).mockReset();
});

describe('/account/followers', () => {
    const open = async (query = {}) => render(await FollowersPage({ searchParams: Promise.resolve(query) }));

    it.each([
        ['Accept', acceptAction, 'Amara Okafor follows you now.'],
        ['Decline', declineAction, 'You declined Amara Okafor. They are not told.'],
    ] as const)('%s a request, and move the focus to the heading', async (label, action, done) => {
        vi.mocked(action).mockResolvedValue({ ok: true });
        api({ '/members/me/privacy/': ok(privacy({ is_private: true })), '/members/me/requests/': ok(listOf([member()])) });
        await open();

        expect(screen.getByText('1 person asks to follow you.')).toBeInTheDocument();
        await userEvent.click(screen.getByRole('button', { name: `${label} Amara Okafor` }));

        expect(action).toHaveBeenCalledWith('amara');
        expect(await screen.findByText(done)).toBeInTheDocument();
        expect(screen.getByRole('heading', { name: 'Requests' })).toHaveFocus();
    });

    it('takes the username from Django, and removes or blocks followers', async () => {
        vi.mocked(removeFollowerAction).mockResolvedValue({ ok: false, message: 'Try again.' });
        vi.mocked(blockAction).mockResolvedValue({ ok: true });
        api({ '/members/me/privacy/': ok(privacy()), '/members/kwame/followers/?page=2': ok({ ...listOf([member()], 21), previous: 'x' }) });
        await open({ followers: '2' });

        const section = screen.getByRole('region', { name: 'Followers' });
        await userEvent.click(within(section).getByText(/^Manage/));
        expect(within(section).getByText(/Your profile is public, so they can follow you again/)).toBeInTheDocument();
        await userEvent.click(within(section).getByRole('button', { name: 'Remove Amara Okafor' }));
        expect(await within(section).findByRole('alert')).toHaveTextContent('Try again.');
        await userEvent.click(within(section).getByRole('button', { name: 'Block Amara Okafor' }));

        expect(blockAction).toHaveBeenCalledWith('amara');
        expect(within(section).getByRole('link', { name: 'Previous' })).toHaveAttribute('href', '/account/followers#followers');
        expect(screen.getByRole('link', { name: 'See your profile' })).toHaveAttribute('href', '/members/kwame');
    });

    it('shows whom the member follows, and says when a list is empty', async () => {
        api({ '/members/me/privacy/': ok(privacy()), '/members/kwame/following/': ok(listOf([member({ follow_state: 'following' })])) });
        await open();

        expect(screen.getByText('You follow 1 person.')).toBeInTheDocument();
        expect(screen.getByRole('button', { name: /^Following Amara Okafor/ })).toBeInTheDocument();
        expect(screen.getByText('Nobody follows you yet. Share the link to your profile.')).toBeInTheDocument();
        // A public profile gets no requests.
        expect(screen.queryByRole('heading', { name: 'Requests' })).toBeNull();
    });
});

describe('/account/privacy', () => {
    const open = async (changes: Partial<Privacy>, more = {}) => {
        api({ '/members/me/privacy/': ok(privacy(changes)), ...more });
        render(await PrivacyPage({ searchParams: Promise.resolve({}) }));
    };
    const isPrivate = () => screen.getByRole('checkbox', { name: 'Private profile' });

    it('says that followers stay before going private', async () => {
        await open({ follower_count: 3 });

        expect(screen.queryByText(/followers stay/)).not.toBeInTheDocument();
        await userEvent.click(isPrivate());

        expect(screen.getByText(/Your 3 followers stay/)).toBeInTheDocument();
        expect(screen.getByRole('link', { name: 'Review your followers' })).toHaveAttribute('href', '/account/followers#followers');
        expect(screen.getByText('Only followers you have accepted see what you turn on.')).toBeInTheDocument();
    });

    it('says that requests will be accepted before going public', async () => {
        await open({ is_private: true, request_count: 2 });
        await userEvent.click(isPrivate());

        expect(screen.getByText(/2 waiting requests to follow you will be accepted when you save/)).toBeInTheDocument();
        expect(screen.getByText(/You can still appear in other people’s lists/)).toBeInTheDocument();
    });

    it('sends all five together and says what came of it', async () => {
        vi.mocked(updatePrivacy).mockResolvedValue({ status: 'success', message: 'Saved.' });
        await open({ show_following: true });
        await userEvent.click(screen.getByRole('checkbox', { name: 'Quizzes played alone' }));
        await userEvent.click(screen.getByRole('button', { name: 'Save privacy' }));

        expect(Object.fromEntries(vi.mocked(updatePrivacy).mock.calls[0]![1])).toEqual({ show_solo_quizzes: 'on', show_following: 'on' });
        expect(await screen.findByText('Saved.')).toBeInTheDocument();
        expect(screen.getByRole('checkbox', { name: 'Quizzes played alone' })).toBeChecked();
    });

    const details = { email: 'k@example.com', display_name: '', bio: '', phone_number: '', avatar: null, age: 16 };

    it.each([
        ['2010-01-01', 'Profiles are private until you are 18.'],
        [null, 'Your profile is private until we know your age.'],
    ])('is locked with date of birth %s', async (date_of_birth, reason) => {
        await open({ is_private: true, is_locked: true }, { '/profiles/me/': ok({ ...details, date_of_birth }) });

        expect(isPrivate()).toBeChecked();
        expect(isPrivate()).toBeDisabled();
        expect(isPrivate()).toHaveAccessibleDescription(expect.stringContaining(reason));
    });

    it('unblocks', async () => {
        vi.mocked(unblockAction).mockResolvedValue({ ok: true });
        await open({}, { '/members/me/blocked/': ok(listOf([member({ follow_state: 'none' })])) });
        await userEvent.click(screen.getByRole('button', { name: 'Unblock Amara Okafor' }));

        expect(unblockAction).toHaveBeenCalledWith('amara');
        expect(screen.getByRole('heading', { name: 'Blocked people' })).toHaveFocus();
        // Their profile is a 404 while they are blocked.
        expect(screen.queryByRole('link', { name: 'Amara Okafor' })).not.toBeInTheDocument();
    });
});

it('tells staff that they have no profile, and leaves the pages out of their menu', async () => {
    api({ '/members/me/': failed(409, 'no_member_profile', 'No profile.') });
    render(await PrivacyPage({ searchParams: Promise.resolve({}) }));
    render(await FollowersPage({ searchParams: Promise.resolve({}) }));
    render(<AccountNav isStaff />);

    expect(screen.getAllByText(/Staff accounts have no profile page/)).toHaveLength(2);
    expect(within(screen.getByRole('navigation')).getAllByRole('link').map((link) => link.textContent)).toEqual([
        'Profile',
        'Saved quizzes',
        'Saved events',
        'Hosting',
        'Your Brand Spaces',
        'Settings',
    ]);
});

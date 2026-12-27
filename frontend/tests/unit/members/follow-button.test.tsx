import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { followAction, unfollowAction } from '@/app/members/actions';
import { FollowButton } from '@/components/members/FollowButton';

import { member } from './fixtures';

const refresh = vi.hoisted(() => vi.fn());

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh }) }));
vi.mock('@/app/members/actions', () => ({ followAction: vi.fn(), unfollowAction: vi.fn() }));

beforeEach(() => {
    refresh.mockReset();
    vi.mocked(followAction).mockReset().mockResolvedValue({ ok: true, followState: 'following' });
    vi.mocked(unfollowAction).mockReset().mockResolvedValue({ ok: true, followState: 'none' });
});

describe('FollowButton', () => {
    it('follows a public member, says so and keeps the focus', async () => {
        render(<FollowButton member={member()} />);

        await userEvent.click(screen.getByRole('button', { name: 'Follow Amara Okafor' }));

        const button = await screen.findByRole('button', { name: /^Following Amara Okafor/ });

        expect(followAction).toHaveBeenCalledWith('amara');
        expect(button).toHaveFocus();
        expect(screen.getByRole('status')).toHaveTextContent('You follow Amara Okafor.');
        expect(refresh).not.toHaveBeenCalled();
    });

    it('asks a private member, and can withdraw the request', async () => {
        vi.mocked(followAction).mockResolvedValue({ ok: true, followState: 'requested' });
        render(<FollowButton member={member({ is_private: true })} refreshes />);

        await userEvent.click(screen.getByRole('button', { name: 'Ask to follow Amara Okafor' }));
        await userEvent.click(await screen.findByRole('button', { name: /^Requested/ }));

        expect(await screen.findByRole('button', { name: 'Ask to follow Amara Okafor' })).toHaveFocus();
        expect(unfollowAction).toHaveBeenCalledWith('amara');
        expect(refresh).toHaveBeenCalledTimes(2);
    });

    it('asks before it stops following a public member', async () => {
        render(<FollowButton member={member({ follow_state: 'following' })} />);
        const button = screen.getByRole('button', { name: /^Following/ });

        await userEvent.click(button);

        expect(unfollowAction).not.toHaveBeenCalled();
        expect(button).toHaveAttribute('aria-expanded', 'true');
        expect(screen.getByText(/You can follow again at any time/)).toBeInTheDocument();

        await userEvent.click(screen.getByRole('button', { name: 'Stop following' }));

        expect(await screen.findByRole('button', { name: 'Follow Amara Okafor' })).toBeInTheDocument();
    });

    it('warns before leaving a private member', async () => {
        render(<FollowButton member={member({ is_private: true, follow_state: 'following' })} />);

        await userEvent.click(screen.getByRole('button', { name: /^Following/ }));

        expect(unfollowAction).not.toHaveBeenCalled();
        expect(screen.getByText(/you will need to ask again/)).toBeInTheDocument();

        await userEvent.click(screen.getByRole('button', { name: 'Stop following' }));

        expect(await screen.findByRole('button', { name: 'Ask to follow Amara Okafor' })).toHaveFocus();
    });

    it('says what went wrong and changes nothing', async () => {
        vi.mocked(followAction).mockResolvedValue({ ok: false, message: 'Too many requests.' });
        render(<FollowButton member={member()} />);

        await userEvent.click(screen.getByRole('button'));

        expect(await screen.findByRole('alert')).toHaveTextContent('Too many requests.');
        expect(screen.getByRole('button', { name: 'Follow Amara Okafor' })).toBeInTheDocument();
    });

    it('sends one request for two quick presses, through the queue it was given', async () => {
        let finish = () => {};
        const send = vi.fn(async (action: () => ReturnType<typeof followAction>) => {
            await new Promise<void>((resolve) => (finish = resolve));

            return action();
        });
        render(<FollowButton member={member()} send={send} />);

        await userEvent.dblClick(screen.getByRole('button'));
        finish();

        await waitFor(() => expect(screen.getByRole('button', { name: /^Following/ })).toBeInTheDocument());
        expect(send).toHaveBeenCalledTimes(1);
    });

    it('follows what the page knows after it is loaded again', () => {
        const { rerender } = render(<FollowButton member={member({ follow_state: 'requested' })} />);

        rerender(<FollowButton member={member({ follow_state: 'following' })} />);

        expect(screen.getByRole('button', { name: /^Following/ })).toBeInTheDocument();
    });

    it('is a word for oneself', () => {
        const { container } = render(<FollowButton member={member({ follow_state: 'self' })} />);

        expect(container).toHaveTextContent(/^You$/);
        expect(screen.queryByRole('button')).toBeNull();
    });

    it('is not there for staff', () => {
        const { container } = render(<FollowButton member={member({ follow_state: null })} />);

        expect(container).toBeEmptyDOMElement();
    });
});

import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

const router = vi.hoisted(() => ({ replace: vi.fn() }));

vi.mock('next/navigation', () => ({ useRouter: () => router, usePathname: () => '/' }));

import { HomeNotice } from '@/components/home-notice';

describe('HomeNotice', () => {
    it('hides on dismiss and drops the notice from the URL', async () => {
        const user = userEvent.setup();

        render(<HomeNotice message="Your account is scheduled for deletion." />);

        expect(screen.getByRole('status')).toHaveTextContent('scheduled for deletion');
        await user.click(screen.getByRole('button', { name: 'Dismiss notice' }));

        expect(screen.queryByRole('status')).not.toBeInTheDocument();
        expect(router.replace).toHaveBeenCalledWith('/', { scroll: false });
    });
});

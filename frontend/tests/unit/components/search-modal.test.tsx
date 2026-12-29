import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const { sent, address, suggestPlaces } = vi.hoisted(() => ({
    sent: vi.fn(),
    address: { path: '/', query: '' },
    suggestPlaces: vi.fn(async () => ['Accra, Ghana']),
}));

vi.mock('@/app/search/actions', () => ({ suggestPlaces }));
vi.mock('next/navigation', () => ({
    usePathname: () => address.path,
    useSearchParams: () => new URLSearchParams(address.query),
}));

/** Like the real one: the page's handler first, then it reads the form and navigates unless that was cancelled. */
vi.mock('next/form', () => ({
    default: ({ onSubmit, ...props }: React.FormHTMLAttributes<HTMLFormElement>) => (
        <form
            {...props}
            onSubmit={(event) => {
                onSubmit?.(event);

                if (!event.defaultPrevented) {
                    event.preventDefault();
                    sent(props.action, Object.fromEntries(new FormData(event.currentTarget)));
                }
            }}
        />
    ),
}));

import { SearchModal } from '@/components/search-modal';

beforeEach(() => {
    // jsdom has the element but not its methods.
    HTMLDialogElement.prototype.showModal = function () {
        this.open = true;
    };
    HTMLDialogElement.prototype.close = function () {
        this.open = false;
        queueMicrotask(() => this.dispatchEvent(new Event('close')));
    };
});
afterEach(() => {
    cleanup();
    sent.mockReset();
    Object.assign(address, { path: '/', query: '' });
});

it('starts on the words, sends all three fields to /search and closes', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<SearchModal isOpen onClose={onClose} />);

    expect(screen.getByRole('searchbox', { name: 'Search for' })).toHaveFocus();
    await user.keyboard('jollof');
    await user.type(screen.getByRole('combobox', { name: 'Town, city or country' }), 'Leeds');
    await user.selectOptions(screen.getByRole('combobox', { name: 'When' }), 'This weekend');
    await user.click(screen.getByRole('button', { name: 'Search' }));

    expect(sent).toHaveBeenCalledWith('/search', { q: 'jollof', place: 'Leeds', date: 'weekend', from: '', to: '' });
    expect(onClose).toHaveBeenCalledOnce();
});

it('can be sent empty', async () => {
    const user = userEvent.setup();
    render(<SearchModal isOpen onClose={vi.fn()} />);

    await user.keyboard('{Enter}');
    expect(sent).toHaveBeenCalledOnce();
});

it('closes without searching', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<SearchModal isOpen onClose={onClose} />);

    await user.click(screen.getByRole('button', { name: 'Close search' }));
    expect(onClose).toHaveBeenCalledOnce();
    expect(sent).not.toHaveBeenCalled();
});

it('starts with the search on the results page, and empty elsewhere', () => {
    Object.assign(address, { path: '/search', query: 'q=jollof&place=Leeds&date=weekend' });
    const { unmount } = render(<SearchModal isOpen onClose={vi.fn()} />);

    expect(screen.getByRole('searchbox', { name: 'Search for' })).toHaveValue('jollof');
    expect(screen.getByLabelText('Town, city or country')).toHaveValue('Leeds');
    expect(screen.getByRole('combobox', { name: 'When' })).toHaveValue('weekend');
    unmount();

    address.path = '/quizzes';
    render(<SearchModal isOpen onClose={vi.fn()} />);
    expect(screen.getByRole('searchbox', { name: 'Search for' })).toHaveValue('');
});

it('suggests places, and works without them', async () => {
    const { unmount } = render(<SearchModal isOpen onClose={vi.fn()} />);

    await waitFor(() => expect(document.querySelector('datalist option')).toHaveAttribute('value', 'Accra, Ghana'));
    unmount();

    suggestPlaces.mockRejectedValueOnce(new Error('offline'));
    render(<SearchModal isOpen onClose={vi.fn()} />);
    await userEvent.type(screen.getByLabelText('Town, city or country'), 'Leeds');
    expect(screen.getByLabelText('Town, city or country')).toHaveValue('Leeds');
});

it('closes with Escape, also when there are words', async () => {
    Object.assign(address, { path: '/search', query: 'q=jollof' });
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<SearchModal isOpen onClose={onClose} />);

    await user.keyboard('{Escape}');
    expect(onClose).toHaveBeenCalledOnce();
});

it('is not there while closed', () => {
    render(<SearchModal isOpen={false} onClose={vi.fn()} />);

    expect(screen.queryByRole('dialog')).toBeNull();
});

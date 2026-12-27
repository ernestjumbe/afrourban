import { act, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

import { NotificationBell } from '@/components/notification-bell';
import { NOTIFICATIONS_READ_EVENT } from '@/lib/notifications-read';

const place = vi.hoisted(() => ({ pathname: '/quizzes' }));
vi.mock('next/navigation', () => ({ usePathname: () => place.pathname }));

const fetchMock = vi.fn();
const answer = (count: number) => ({ status: 200, json: async () => ({ count }) });
const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
const bell = () => screen.getByRole('link');

function setVisible(isVisible: boolean) {
    vi.spyOn(document, 'visibilityState', 'get').mockReturnValue(isVisible ? 'visible' : 'hidden');
    document.dispatchEvent(new Event('visibilitychange'));
}

beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal('fetch', fetchMock);
    fetchMock.mockReset().mockResolvedValue(answer(3));
    place.pathname = '/quizzes';
});

afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
});

it('asks on load and every minute, and says the number in words', async () => {
    render(<NotificationBell />);
    expect(bell()).toHaveAccessibleName('Notifications');
    await wait(1);
    expect(fetchMock).toHaveBeenCalledExactlyOnceWith('/api/notifications/count', expect.objectContaining({ cache: 'no-store' }));
    expect(bell()).toHaveAccessibleName('Notifications, 3 unread');
    expect(bell()).toHaveAttribute('href', '/notifications');

    await wait(59_000);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    await wait(1_000);
    expect(fetchMock).toHaveBeenCalledTimes(2);
});

it.each([
    [0, ''],
    [9, '9'],
    [10, '9+'],
])('shows %i as "%s"', async (count, shown) => {
    fetchMock.mockResolvedValue(answer(count));
    render(<NotificationBell />);
    await wait(1);
    expect(bell()).toHaveTextContent(shown);
    expect(bell()).toHaveAccessibleName(count ? `Notifications, ${count} unread` : 'Notifications');
});

it('asks again when the page changes and when notifications were read', async () => {
    const { rerender } = render(<NotificationBell />);
    await wait(1);
    place.pathname = '/notifications';
    rerender(<NotificationBell />);
    await wait(1);
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(bell()).toHaveAttribute('aria-current', 'page');

    fetchMock.mockResolvedValue(answer(0));
    window.dispatchEvent(new Event(NOTIFICATIONS_READ_EVENT));
    await wait(1);
    expect(bell()).toHaveAccessibleName('Notifications');
});

it('does not ask in a hidden tab, and asks at once when it is shown again', async () => {
    render(<NotificationBell />);
    await wait(1);
    setVisible(false);
    await wait(300_000);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    setVisible(true);
    await wait(1);
    expect(fetchMock).toHaveBeenCalledTimes(2);
});

it('does not ask during a game, and starts again after it', async () => {
    place.pathname = '/quizzes/games/K7MPQ4';
    const { rerender } = render(<NotificationBell />);
    setVisible(true);
    window.dispatchEvent(new Event(NOTIFICATIONS_READ_EVENT));
    await wait(300_000);
    expect(fetchMock).not.toHaveBeenCalled();

    place.pathname = '/quizzes/4';
    rerender(<NotificationBell />);
    await wait(1);
    expect(fetchMock).toHaveBeenCalledTimes(1);
});

it('stops when it goes away, as after signing out', async () => {
    const { unmount } = render(<NotificationBell />);
    await wait(1);
    unmount();
    await wait(300_000);
    expect(fetchMock).toHaveBeenCalledTimes(1);
});

it('keeps its number when there is no answer', async () => {
    render(<NotificationBell />);
    await wait(1);
    fetchMock.mockResolvedValue({ status: 204 });
    await wait(60_000);
    fetchMock.mockRejectedValue(new Error('offline'));
    await wait(60_000);
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(bell()).toHaveAccessibleName('Notifications, 3 unread');
});

it('ignores an answer that a newer one has overtaken', async () => {
    let arrive: (value: unknown) => void = () => undefined;
    fetchMock.mockReturnValueOnce(new Promise((resolve) => (arrive = resolve))).mockResolvedValue(answer(0));
    render(<NotificationBell />);
    window.dispatchEvent(new Event(NOTIFICATIONS_READ_EVENT));
    await wait(1);
    arrive(answer(5));
    await wait(1);
    expect(bell()).toHaveAccessibleName('Notifications');
});

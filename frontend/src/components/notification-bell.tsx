'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Bell } from 'lucide-react';

import { NOTIFICATIONS_READ_EVENT } from '@/lib/notifications-read';

const INTERVAL_MS = 60_000;
const SHOWN_MAX = 9;

/** The number now, or null to keep the last one: the login has expired, or something failed. */
async function fetchCount(signal: AbortSignal): Promise<number | null> {
    try {
        const response = await fetch('/api/notifications/count', { cache: 'no-store', signal });
        const body: unknown = response.status === 200 ? await response.json() : null;

        return typeof body === 'object' && body && 'count' in body && typeof body.count === 'number' ? body.count : null;
    } catch {
        return null;
    }
}

/**
 * Link to `/notifications` with the number of unread ones. It asks when the page
 * changes, every minute while the tab is visible, and when some were read. Not
 * in a game: there the browser never has two requests open at once.
 */
export function NotificationBell({ onFollow }: { onFollow?: () => void }) {
    const pathname = usePathname();
    const [count, setCount] = useState(0);
    const isInGame = Boolean(pathname?.startsWith('/quizzes/games/'));

    useEffect(() => {
        if (isInGame) {
            return;
        }

        let request: AbortController | undefined;

        const ask = async () => {
            if (document.visibilityState !== 'visible') {
                return;
            }

            // The route only reads, so a request that is out of date can be dropped.
            request?.abort();
            request = new AbortController();

            const { signal } = request;
            const found = await fetchCount(signal);

            if (found !== null && !signal.aborted) {
                setCount(found);
            }
        };
        const askNow = () => void ask();
        const timer = setInterval(askNow, INTERVAL_MS);

        askNow();
        document.addEventListener('visibilitychange', askNow);
        window.addEventListener(NOTIFICATIONS_READ_EVENT, askNow);

        return () => {
            request?.abort();
            clearInterval(timer);
            document.removeEventListener('visibilitychange', askNow);
            window.removeEventListener(NOTIFICATIONS_READ_EVENT, askNow);
        };
    }, [pathname, isInGame]);

    return (
        <Link
            href="/notifications"
            // The page is different on every visit.
            prefetch={false}
            onClick={onFollow}
            className="icon-button notification-bell"
            aria-label={count > 0 ? `Notifications, ${count} unread` : 'Notifications'}
            aria-current={pathname === '/notifications' ? 'page' : undefined}
        >
            <Bell size={22} aria-hidden="true" />
            {count > 0 ? (
                <span aria-hidden="true" className="notification-bell__count">
                    {count > SHOWN_MAX ? `${SHOWN_MAX}+` : count}
                </span>
            ) : null}
        </Link>
    );
}

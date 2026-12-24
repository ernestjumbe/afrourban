'use client';

import { usePathname, useRouter } from 'next/navigation';
import { useState } from 'react';

type HomeNoticeProps = {
    message: string;
};

/**
 * A one-off status line from a `?notice=` redirect.
 *
 * `'use client'` boundary: dismissing hides it and drops the query string, so
 * a reload or a shared link does not bring it back.
 */
export function HomeNotice({ message }: HomeNoticeProps) {
    const [isVisible, setIsVisible] = useState(true);
    const router = useRouter();
    const pathname = usePathname();

    if (!isVisible) {
        return null;
    }

    return (
        <div className="homepage-notice" role="status">
            <p className="homepage-notice__text">{message}</p>
            <button
                type="button"
                className="icon-button"
                aria-label="Dismiss notice"
                onClick={() => {
                    setIsVisible(false);
                    router.replace(pathname, { scroll: false });
                }}
            >
                <svg aria-hidden="true" width={22} height={22} fill="none" stroke="currentColor" strokeWidth={1.75} viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M6 6l12 12M18 6 6 18" />
                </svg>
            </button>
        </div>
    );
}

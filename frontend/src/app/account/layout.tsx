import type { ReactNode } from 'react';
import { headers } from 'next/headers';
import { redirect } from 'next/navigation';

import { auth } from '@/auth';
import { pageMetadata } from '@/lib/share/metadata';

import { AccountNav } from './_components/AccountNav';

export const metadata = pageMetadata('account', {
    title: { template: '%s, account', default: 'Account' },
    robots: { index: false, follow: false },
});

/**
 * Signed-in account area — `/account/**`
 *
 * The proxy already redirects signed-out visitors; this check covers requests
 * where Auth.js is not configured. Pages below fetch their own data.
 */
export default async function AccountLayout({ children }: { children: ReactNode }) {
    const pathname = (await headers()).get('x-afrourban-pathname') ?? '/account';
    const session = await auth();

    if (!session?.user) {
        redirect(`/login?callbackUrl=${encodeURIComponent(pathname)}`);
    }

    return (
        <div className="account-area">
            <header className="grid gap-6">
                <h1 className="title">Your account</h1>
                <AccountNav pathname={pathname} isStaff={session.user.isStaff} />
            </header>
            {children}
        </div>
    );
}

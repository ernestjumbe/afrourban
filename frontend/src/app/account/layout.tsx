import type { ReactNode } from 'react';
import type { Metadata } from 'next';
import { headers } from 'next/headers';
import { redirect } from 'next/navigation';

import { auth } from '@/auth';

import { AccountNav } from './_components/AccountNav';

export const metadata: Metadata = {
    title: { template: '%s · Account', default: 'Account' },
    robots: { index: false, follow: false },
};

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
        <div className="mx-auto flex w-full max-w-[960px] flex-col gap-10">
            <header className="flex flex-col gap-6">
                <div>
                    <p className="text-[11px] font-bold uppercase tracking-[3px] text-[var(--color-gold)]">Your account</p>
                    <h1 className="mt-2 font-[family-name:var(--font-display)] text-[clamp(2.25rem,5vw,3.5rem)] leading-none text-white">
                        Make it yours.
                    </h1>
                </div>
                <AccountNav pathname={pathname} />
            </header>
            {children}
        </div>
    );
}

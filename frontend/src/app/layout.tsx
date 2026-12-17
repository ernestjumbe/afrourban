import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import { SessionProvider } from 'next-auth/react';

import { PageShell } from '@/components/page-shell';
import { getRuntimeConfig } from '@/lib/env';
import { siteShell } from '@/lib/site-config';

import './globals.css';

export const metadata: Metadata = {
    title: {
        default: siteShell.wordmark,
        template: `%s | ${siteShell.wordmark}`,
    },
    description: siteShell.description,
};

type RootLayoutProps = Readonly<{
    children: ReactNode;
}>;

export default function RootLayout({ children }: RootLayoutProps) {
    getRuntimeConfig();
    // Not secret: the image tag (sha-<commit>) set by the deploy stack.
    const releaseId = process.env.RELEASE_ID || 'dev';

    return (
        <html lang="en">
            <body>
                <SessionProvider>
                    <PageShell releaseId={releaseId}>{children}</PageShell>
                </SessionProvider>
            </body>
        </html>
    );
}
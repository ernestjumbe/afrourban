import type { Metadata, Viewport } from 'next';
import type { ReactNode } from 'react';
import { SessionProvider } from 'next-auth/react';

import { PageShell } from '@/components/page-shell';
import { getRuntimeConfig } from '@/lib/env';
import { siteShell } from '@/lib/site-config';
import { DEFAULT_THEME, themeScript } from '@/lib/theme';

import './globals.css';

export const metadata: Metadata = {
    title: {
        default: `${siteShell.wordmark}: ${siteShell.tagline}`,
        template: `%s | ${siteShell.wordmark}`,
    },
    description: siteShell.description,
};

export const viewport: Viewport = {
    themeColor: '#0e0e0e',
};

type RootLayoutProps = Readonly<{
    children: ReactNode;
}>;

export default function RootLayout({ children }: RootLayoutProps) {
    getRuntimeConfig();
    // Not secret: the image tag (sha-<commit>) set by the deploy stack.
    const releaseId = process.env.RELEASE_ID || 'dev';

    return (
        // The head script may change data-theme before React starts, hence suppressHydrationWarning.
        <html lang="en" data-theme={DEFAULT_THEME} suppressHydrationWarning>
            <head>
                <script dangerouslySetInnerHTML={{ __html: themeScript }} />
            </head>
            <body>
                <SessionProvider>
                    <PageShell releaseId={releaseId}>{children}</PageShell>
                </SessionProvider>
            </body>
        </html>
    );
}

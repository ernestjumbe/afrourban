import type { Metadata, Viewport } from 'next';
import type { ReactNode } from 'react';
import { SessionProvider } from 'next-auth/react';

import { PageShell } from '@/components/page-shell';
import { TagManager } from '@/components/tag-manager';
import { getRuntimeConfig } from '@/lib/env';
import { pageMetadata } from '@/lib/share/metadata';
import { sharePage } from '@/lib/share/pages';
import { siteShell } from '@/lib/site-config';
import { DEFAULT_THEME, themeScript } from '@/lib/theme';

import './globals.css';

/** The homepage's tags, and what every other page starts from. */
export function generateMetadata(): Metadata {
    return pageMetadata('home', {
        // Share tags need full addresses. Pages drawn during the build get the SITE_URL of the build.
        metadataBase: new URL(getRuntimeConfig().siteUrl),
        title: { default: sharePage('home').title, template: `%s | ${siteShell.wordmark}` },
    });
}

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
        // Error reports from the browser read data-release (docs/features/google-tag-manager/sentry-tag.html).
        <html lang="en" data-theme={DEFAULT_THEME} data-release={releaseId} suppressHydrationWarning>
            <head>
                <script dangerouslySetInnerHTML={{ __html: themeScript }} />
            </head>
            <body>
                <SessionProvider>
                    <PageShell releaseId={releaseId}>{children}</PageShell>
                    <TagManager />
                </SessionProvider>
            </body>
        </html>
    );
}

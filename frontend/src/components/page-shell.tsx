'use client';

import type { ReactNode } from 'react';
import Link from 'next/link';
import { signOut, useSession } from 'next-auth/react';

import { Logo } from '@/components/logo';
import { SiteNavigation } from '@/components/site-navigation';
import { useTheme } from '@/components/use-theme';
import { openCookieSettings } from '@/lib/cookie-consent';
import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';
import { getVisibleNavigationItems, legalNavigation, siteShell, socialLinks, type SiteNavigationItem } from '@/lib/site-config';
import { GTM_ID } from '@/lib/tag-manager';

type PageShellProps = {
    children: ReactNode;
    navigationItems?: SiteNavigationItem[];
    wordmark?: string;
    /** Deployed release (image tag), read server-side from RELEASE_ID by the root layout. */
    releaseId?: string;
};

function SiteFooter({ wordmark, items, releaseId }: { wordmark: string; items: SiteNavigationItem[]; releaseId: string }) {
    return (
        <footer className="site-footer">
            <div className="page-width site-footer__inner">
                <div className="site-footer__top">
                    <div>
                        <Link href="/" aria-label={wordmark} className="site-footer__brand">
                            <Logo variant="stacked" />
                        </Link>
                        <p className="site-footer__tagline">{siteShell.tagline}</p>
                    </div>
                    <div className="site-footer__navs">
                        <nav aria-label="Footer">
                            <ul className="site-footer__links">
                                {items.map((item) => (
                                    <li key={item.href}>
                                        <Link href={item.href}>{item.label}</Link>
                                    </li>
                                ))}
                            </ul>
                        </nav>
                        <nav aria-label="Social media">
                            <ul className="site-footer__links">
                                {socialLinks.map((link) => (
                                    <li key={link.href}>
                                        <a href={link.href}>{link.label}</a>
                                    </li>
                                ))}
                            </ul>
                        </nav>
                    </div>
                </div>
                <div className="site-footer__bottom">
                    <nav aria-label="Legal">
                        <ul className="site-footer__links">
                            {legalNavigation.map((link) => (
                                <li key={link.slug}>
                                    <Link href={link.href}>{link.label}</Link>
                                </li>
                            ))}
                            {/* Without Tag Manager there is nothing to choose, and no banner. */}
                            {GTM_ID ? (
                                <li>
                                    <button type="button" onClick={openCookieSettings}>
                                        Cookie settings
                                    </button>
                                </li>
                            ) : null}
                        </ul>
                    </nav>
                    <span>&copy; {new Date().getFullYear()} AfroUrban</span>
                    <span data-testid="release-id">Release {releaseId}</span>
                    {/* The licence of the place list asks for the first two. Saved addresses can come from OpenStreetMap,
                        and they show on many pages. */}
                    {EVENTS_AND_BRAND_SPACES_ENABLED ? (
                        <span className="site-footer__credit">
                            Place names from <a href="https://www.geonames.org/">GeoNames</a>,{' '}
                            <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Addresses{' '}
                            <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>.
                        </span>
                    ) : null}
                </div>
            </div>
        </footer>
    );
}

/** Header, main landmark and footer around every page. Colours come from `data-theme` on `<html>`. */
export function PageShell({
    children,
    navigationItems = getVisibleNavigationItems(),
    wordmark = siteShell.wordmark,
    releaseId = 'dev',
}: PageShellProps) {
    const { theme, toggleTheme } = useTheme();
    const { status } = useSession();

    return (
        <div className="page">
            <a className="btn skip-link" href="#main-content">
                Skip to content
            </a>

            <SiteNavigation
                items={navigationItems}
                wordmark={wordmark}
                theme={theme}
                onToggleTheme={toggleTheme}
                isAuthenticated={status === 'authenticated'}
                onSignOut={() => void signOut({ redirectTo: '/' })}
            />

            <main className="page-main" id="main-content">
                <div className="page-width">{children}</div>
            </main>

            <SiteFooter wordmark={wordmark} items={navigationItems} releaseId={releaseId} />
        </div>
    );
}

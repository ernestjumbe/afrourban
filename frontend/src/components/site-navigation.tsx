'use client';

import { useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Menu, Moon, Search, Sun, X } from 'lucide-react';

import { Logo } from '@/components/logo';
import { NotificationBell } from '@/components/notification-bell';
import { SearchModal } from '@/components/search-modal';
import type { SiteNavigationItem } from '@/lib/site-config';
import type { ThemeName } from '@/lib/theme';

type SiteNavigationProps = {
    items: SiteNavigationItem[];
    wordmark: string;
    theme: ThemeName;
    onToggleTheme: () => void;
    /** When true, the login links become account links and logout buttons. */
    isAuthenticated?: boolean;
    onSignOut?: () => void;
};

const loginHref = '/login';
const accountHref = '/account';

function isCurrent(pathname: string | null, href: string): boolean {
    return pathname === href || Boolean(pathname?.startsWith(`${href}/`));
}

/**
 * Site header: logo, main menu, account links, search and the theme switch.
 * Below 900px the links move into a full-width menu under the header.
 */
export function SiteNavigation({ items, wordmark, theme, onToggleTheme, isAuthenticated = false, onSignOut }: SiteNavigationProps) {
    const [searchOpen, setSearchOpen] = useState(false);
    const [menuOpen, setMenuOpen] = useState(false);
    const pathname = usePathname();
    const accountItems = isAuthenticated ? [{ label: 'Account', href: accountHref }] : [{ label: 'Log in', href: loginHref }];

    function closeMenu() {
        setMenuOpen(false);
    }

    return (
        <header
            className="site-header"
            onKeyDown={(event) => {
                if (event.key === 'Escape') {
                    closeMenu();
                }
            }}
        >
            <nav aria-label="Primary" className="page-width site-header__row">
                <Link href="/" aria-label={wordmark} className="site-header__logo" onClick={closeMenu}>
                    <Logo variant="lockup" />
                </Link>

                <div className="site-header__right">
                    <ul className="site-header__links">
                        {[...items, ...accountItems].map((item) => (
                            <li key={item.href}>
                                <Link href={item.href} className="site-header__link" aria-current={isCurrent(pathname, item.href) ? 'page' : undefined}>
                                    {item.label}
                                </Link>
                            </li>
                        ))}
                        {isAuthenticated ? (
                            <li>
                                <button type="button" onClick={onSignOut} className="site-header__link">
                                    Log out
                                </button>
                            </li>
                        ) : null}
                    </ul>

                    <div className="site-header__tools">
                        <button type="button" onClick={() => setSearchOpen(true)} className="icon-button" aria-label="Open search">
                            <Search size={22} aria-hidden="true" />
                        </button>
                        {isAuthenticated ? <NotificationBell onFollow={closeMenu} /> : null}
                        <button
                            type="button"
                            onClick={onToggleTheme}
                            className="icon-button"
                            aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
                        >
                            {theme === 'dark' ? <Sun size={22} aria-hidden="true" /> : <Moon size={22} aria-hidden="true" />}
                        </button>
                        <button
                            type="button"
                            className="icon-button site-header__menu-button"
                            onClick={() => setMenuOpen((isOpen) => !isOpen)}
                            aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
                            aria-expanded={menuOpen}
                            aria-controls="mobile-navigation"
                        >
                            {menuOpen ? <X size={26} aria-hidden="true" /> : <Menu size={26} aria-hidden="true" />}
                        </button>
                    </div>
                </div>
            </nav>

            <nav id="mobile-navigation" aria-label="Mobile primary" className="site-menu" data-open={menuOpen} inert={!menuOpen}>
                <ul>
                    {items.map((item) => (
                        <li key={item.href}>
                            <Link
                                href={item.href}
                                onClick={closeMenu}
                                className="site-menu__link"
                                aria-current={isCurrent(pathname, item.href) ? 'page' : undefined}
                            >
                                {item.label}
                            </Link>
                        </li>
                    ))}
                    {accountItems.map((item) => (
                        <li key={item.href}>
                            <Link href={item.href} onClick={closeMenu} className="site-menu__link site-menu__link--account">
                                {item.label}
                            </Link>
                        </li>
                    ))}
                    {isAuthenticated ? (
                        <li>
                            <button
                                type="button"
                                onClick={() => {
                                    closeMenu();
                                    onSignOut?.();
                                }}
                                className="site-menu__link site-menu__link--account"
                            >
                                Log out
                            </button>
                        </li>
                    ) : null}
                </ul>
            </nav>

            <SearchModal isOpen={searchOpen} onClose={() => setSearchOpen(false)} />
        </header>
    );
}

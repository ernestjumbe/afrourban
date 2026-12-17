'use client';

import { useState } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { Menu, Search, X } from 'lucide-react';

import { SearchModal } from '@/components/search-modal';
import type { SiteNavigationItem, ThemeTokens } from '@/lib/site-config';

type SiteNavigationProps = {
    items: SiteNavigationItem[];
    wordmark: string;
    isDark: boolean;
    tokens: ThemeTokens;
    onToggleTheme: () => void;
    /** When true, the login links become logout buttons. */
    isAuthenticated?: boolean;
    onSignOut?: () => void;
};

type ThemeToggleButtonProps = {
    isDark: boolean;
    tokens: ThemeTokens;
    onToggleTheme: () => void;
    className?: string;
};

type SearchButtonProps = {
    tokens: ThemeTokens;
    onOpenSearch: () => void;
    className?: string;
};

function SearchIcon({ className = '' }: { className?: string }) {
    return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className={className}>
            <circle cx="11" cy="11" r="7" />
            <path d="m20 20-3.5-3.5" />
        </svg>
    );
}

function ThemeToggleButton({ isDark, tokens, onToggleTheme, className = '' }: ThemeToggleButtonProps) {
    return (
        <button
            type="button"
            onClick={onToggleTheme}
            aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
            className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-full border px-4 text-[11px] font-bold uppercase tracking-[1.5px] transition-colors ${tokens.border} ${tokens.chipBg} ${tokens.text} hover:border-[var(--color-gold)]/50 hover:text-[var(--color-gold)] ${className}`.trim()}
        >
            <span aria-hidden="true" className="text-[var(--color-gold)]">
                {isDark ? '◐' : '◑'}
            </span>
            {isDark ? 'Light' : 'Dark'}
        </button>
    );
}

function SearchButton({ tokens, onOpenSearch, className = '' }: SearchButtonProps) {
    return (
        <button
            className={`min-h-10 items-center justify-center gap-2 rounded-full border px-4 text-[11px] font-bold uppercase tracking-[1.5px] transition-colors ${tokens.border} ${tokens.cardBg} ${tokens.textMuted} hover:border-[var(--color-gold)]/50 hover:text-[var(--color-gold)] ${className}`.trim()}
            type="button"
            onClick={onOpenSearch}
            aria-label="Open search"
        >
            <SearchIcon className="h-[18px] w-[18px]" />
            Search
        </button>
    );
}

const loginHref = '/login';
const accountHref = '/account';

export function SiteNavigation({
    items,
    wordmark,
    isDark,
    tokens,
    onToggleTheme,
    isAuthenticated = false,
    onSignOut,
}: SiteNavigationProps) {
    const [searchOpen, setSearchOpen] = useState(false);
    const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
    const dividerClass = isDark ? 'border-white/[0.06]' : 'border-black/[0.06]';

    return (
        <div>
            <nav className={`fixed top-0 left-0 right-0 z-50 border-b ${tokens.navBorder} ${tokens.navBg} backdrop-blur-md`} aria-label="Primary">
                <div className="relative h-[6px] w-full overflow-hidden bg-[var(--color-gold)]" data-testid="page-shell-trim" aria-hidden="true">
                    <svg className="absolute inset-0 h-full w-full" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="none">
                        <defs>
                            <pattern id="trimRegister" x="0" y="0" width="12" height="6" patternUnits="userSpaceOnUse">
                                <polygon points="0,6 6,0 12,6" fill="rgba(0,0,0,0.25)" />
                            </pattern>
                        </defs>
                        <rect width="100%" height="100%" fill="url(#trimRegister)" />
                    </svg>
                </div>
                <div className="mx-auto max-w-[1400px] px-6 md:px-16">
                    <div className="flex h-16 items-center justify-between">
                        <Link href="/" aria-label={wordmark} className="flex items-center gap-3">
                            <Image
                                src="/logo.svg"
                                alt=""
                                width={108}
                                height={45}
                                className={`h-9 w-auto ${isDark ? '' : 'brightness-0'}`}
                                priority
                            />
                        </Link>
                        <ul className="hidden list-none items-center gap-8 p-0 md:flex">
                            {items.map((item) => (
                                <li key={item.href}>
                                    <Link
                                        href={item.href}
                                        className={`text-[12px] font-medium uppercase tracking-[2px] transition-colors hover:text-[var(--color-gold-light)] ${item.isPrimary ? 'text-[var(--color-gold)]' : tokens.textMuted}`}
                                    >
                                        {item.label}
                                    </Link>
                                </li>
                            ))}
                        </ul>
                        <div className="flex items-center gap-5">
                            <SearchButton tokens={tokens} onOpenSearch={() => setSearchOpen(true)} className="hidden md:inline-flex" />
                            <button
                                type="button"
                                onClick={() => setSearchOpen(true)}
                                className={`cursor-pointer border-none bg-transparent p-1.5 transition-colors md:hidden ${tokens.textMuted} hover:text-[var(--color-gold)]`}
                                aria-label="Open search"
                            >
                                <Search size={20} strokeWidth={1.5} aria-hidden="true" />
                            </button>
                            {isAuthenticated ? (
                                <Link
                                    href={accountHref}
                                    className={`hidden text-[12px] font-medium uppercase tracking-[2px] transition-colors hover:text-[var(--color-gold-light)] md:inline-flex ${tokens.textMuted}`}
                                >
                                    Account
                                </Link>
                            ) : null}
                            {isAuthenticated ? (
                                <button
                                    type="button"
                                    onClick={onSignOut}
                                    className="hidden cursor-pointer border-none bg-transparent p-0 text-[12px] font-medium uppercase tracking-[2px] text-[var(--color-gold)] transition-colors hover:text-[var(--color-gold-light)] md:inline-flex"
                                >
                                    Logout
                                </button>
                            ) : (
                                <Link
                                    href={loginHref}
                                    className="hidden text-[12px] font-medium uppercase tracking-[2px] text-[var(--color-gold)] transition-colors hover:text-[var(--color-gold-light)] md:inline-flex"
                                >
                                    Login
                                </Link>
                            )}
                            <button
                                type="button"
                                className={`-mr-2 p-2 transition-colors md:hidden ${tokens.textMuted} hover:text-[var(--color-gold)]`}
                                onClick={() => setMobileMenuOpen((currentValue) => !currentValue)}
                                aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
                                aria-expanded={mobileMenuOpen}
                                aria-controls="mobile-navigation"
                            >
                                {mobileMenuOpen ? <X size={24} aria-hidden="true" /> : <Menu size={24} aria-hidden="true" />}
                            </button>
                        </div>
                    </div>
                </div>
            </nav>

            <ThemeToggleButton
                isDark={isDark}
                tokens={tokens}
                onToggleTheme={onToggleTheme}
                className="fixed right-6 bottom-6 z-40 shadow-lg backdrop-blur-md"
            />

            {mobileMenuOpen && (
                <div
                    className={`fixed inset-0 z-40 md:hidden ${isDark ? 'bg-black/60' : 'bg-black/30'} backdrop-blur-sm`}
                    onClick={() => setMobileMenuOpen(false)}
                    aria-hidden="true"
                />
            )}
            <div
                id="mobile-navigation"
                className={`fixed top-[70px] right-0 z-40 flex h-[calc(100dvh-70px)] w-72 flex-col border-l transition-transform duration-300 ease-out md:hidden ${isDark ? 'border-white/[0.06] bg-[#141414]' : 'border-black/[0.06] bg-white shadow-xl'}`}
                style={{ transform: mobileMenuOpen ? 'translateX(0)' : 'translateX(100%)' }}
                inert={!mobileMenuOpen}
            >
                <div className="h-[3px] w-full shrink-0 bg-[var(--color-gold)]" />
                <nav className="flex flex-1 flex-col gap-1 px-7 py-8" aria-label="Mobile primary">
                    {items.map((item, index) => (
                        <Link
                            key={item.href}
                            href={item.href}
                            onClick={() => setMobileMenuOpen(false)}
                            className={`w-full border-b py-3.5 text-left text-[13px] font-medium uppercase tracking-[2px] transition-all duration-300 ease-out hover:text-[var(--color-gold)] ${dividerClass} ${tokens.textMuted}`}
                            style={{
                                opacity: mobileMenuOpen ? 1 : 0,
                                transform: mobileMenuOpen ? 'translateX(0)' : 'translateX(20px)',
                                transitionDelay: mobileMenuOpen ? `${80 + index * 40}ms` : '0ms',
                            }}
                        >
                            {item.label}
                        </Link>
                    ))}
                </nav>
                <div className={`flex shrink-0 flex-col gap-5 border-t px-7 py-6 ${dividerClass}`}>
                    {isAuthenticated ? (
                        <Link
                            href={accountHref}
                            onClick={() => setMobileMenuOpen(false)}
                            className={`text-[13px] font-medium uppercase tracking-[2px] transition-colors hover:text-[var(--color-gold-light)] ${tokens.textMuted}`}
                        >
                            Account
                        </Link>
                    ) : null}
                    {isAuthenticated ? (
                        <button
                            type="button"
                            onClick={() => {
                                setMobileMenuOpen(false);
                                onSignOut?.();
                            }}
                            className="cursor-pointer border-none bg-transparent p-0 text-left text-[13px] font-medium uppercase tracking-[2px] text-[var(--color-gold)] transition-colors hover:text-[var(--color-gold-light)]"
                        >
                            Logout
                        </button>
                    ) : (
                        <Link
                            href={loginHref}
                            onClick={() => setMobileMenuOpen(false)}
                            className="text-[13px] font-medium uppercase tracking-[2px] text-[var(--color-gold)] transition-colors hover:text-[var(--color-gold-light)]"
                        >
                            Login
                        </Link>
                    )}
                    <Image
                        src="/logo.svg"
                        alt=""
                        width={108}
                        height={45}
                        className={`h-6 w-auto ${isDark ? 'opacity-30' : 'brightness-0 opacity-20'}`}
                    />
                </div>
            </div>

            <div className="h-[70px]" />

            {/* Header accent */}
            <div className="relative h-1.5 w-full overflow-hidden" aria-hidden="true">
                <svg className="absolute inset-0 h-full w-full" preserveAspectRatio="none">
                    <defs>
                        <pattern id="headerAccentRegister" width="16" height="6" patternUnits="userSpaceOnUse">
                            <polygon points="0,6 8,0 16,6" fill="var(--color-gold)" opacity="0.35" />
                        </pattern>
                    </defs>
                    <rect width="100%" height="100%" fill="url(#headerAccentRegister)" />
                </svg>
            </div>

            <SearchModal isOpen={searchOpen} isDark={isDark} tokens={tokens} onClose={() => setSearchOpen(false)} />
        </div>
    );
}

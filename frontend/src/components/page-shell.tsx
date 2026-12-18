'use client';

import { useState, type CSSProperties, type ReactNode, type SVGProps } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { signOut, useSession } from 'next-auth/react';

import { SiteNavigation } from '@/components/site-navigation';
import { getThemeTokens, getVisibleNavigationItems, legalNavigation, siteShell, type SiteNavigationItem, type ThemeTokens } from '@/lib/site-config';

type PageShellProps = {
    children: ReactNode;
    navigationItems?: SiteNavigationItem[];
    wordmark?: string;
    /** Deployed release (image tag), read server-side from RELEASE_ID by the root layout. */
    releaseId?: string;
};

const socialLinks = [
    { label: 'Instagram', href: '#' },
    { label: 'Facebook', href: '#' },
    { label: 'TikTok', href: '#' },
    { label: 'WhatsApp', href: '#' },
];

function getPageShellPatternStyle(isDark: boolean): CSSProperties {
    return {
        backgroundImage: isDark
            ? 'linear-gradient(135deg, transparent 0 44%, rgba(245, 230, 208, 0.03) 44% 50%, transparent 50% 100%), linear-gradient(225deg, transparent 0 44%, rgba(245, 230, 208, 0.024) 44% 50%, transparent 50% 100%), radial-gradient(circle at 20% 20%, rgba(212, 160, 23, 0.04) 0 1px, transparent 2px), linear-gradient(180deg, rgba(255, 255, 255, 0.02), transparent 36%)'
            : 'linear-gradient(135deg, transparent 0 44%, rgba(26, 26, 26, 0.03) 44% 50%, transparent 50% 100%), linear-gradient(225deg, transparent 0 44%, rgba(26, 26, 26, 0.02) 44% 50%, transparent 50% 100%), radial-gradient(circle at 20% 20%, rgba(212, 160, 23, 0.05) 0 1px, transparent 2px), linear-gradient(180deg, rgba(26, 26, 26, 0.03), transparent 36%)',
        backgroundPosition: '0 0, 48px 48px, 0 0, 0 0',
        backgroundSize: '96px 96px, 96px 96px, 240px 240px, 100% 100%',
    };
}

function getPageShellMotifStyle(isDark: boolean): CSSProperties {
    return {
        width: 'clamp(9rem, 22vw, 19rem)',
        background: isDark
            ? 'linear-gradient(135deg, rgba(245, 230, 208, 0.16) 0 12%, transparent 12% 24%, rgba(245, 230, 208, 0.08) 24% 36%, transparent 36% 100%), repeating-linear-gradient(45deg, rgba(212, 160, 23, 0.16) 0 2px, transparent 2px 18px)'
            : 'linear-gradient(135deg, rgba(26, 26, 26, 0.08) 0 12%, transparent 12% 24%, rgba(212, 160, 23, 0.08) 24% 36%, transparent 36% 100%), repeating-linear-gradient(45deg, rgba(212, 160, 23, 0.14) 0 2px, transparent 2px 18px)',
    };
}

function getPageShellTrimOverlayStyle(isDark: boolean): CSSProperties {
    return {
        background: isDark
            ? 'linear-gradient(135deg, rgba(26, 26, 26, 0.25) 25%, transparent 25%) 0 0 / 12px 12px, linear-gradient(225deg, rgba(26, 26, 26, 0.25) 25%, transparent 25%) 0 0 / 12px 12px'
            : 'linear-gradient(135deg, rgba(255, 255, 255, 0.35) 25%, transparent 25%) 0 0 / 12px 12px, linear-gradient(225deg, rgba(255, 255, 255, 0.35) 25%, transparent 25%) 0 0 / 12px 12px',
    };
}

const pageShellMainStyle: CSSProperties = {
    padding: 'clamp(var(--space-2xl), 6vw, var(--space-4xl)) 0 var(--space-4xl)',
};

const IconInstagram = (props: SVGProps<SVGSVGElement>) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" {...props}>
        <rect x="2" y="2" width="20" height="20" rx="5" />
        <circle cx="12" cy="12" r="5" />
        <circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none" />
    </svg>
);
const IconTikTok = (props: SVGProps<SVGSVGElement>) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" {...props}>
        <path d="M9 12a4 4 0 1 0 4 4V4a5 5 0 0 0 5 5" />
    </svg>
);
const IconFacebook = (props: SVGProps<SVGSVGElement>) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" {...props}>
        <path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z" />
    </svg>
);
const IconWhatsApp = (props: SVGProps<SVGSVGElement>) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" {...props}>
        <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
    </svg>
);

function SiteFooter({ wordmark, tokens, isDark, releaseId }: { wordmark: string; tokens: ThemeTokens; isDark: boolean; releaseId: string }) {
    return (
        <footer className="mt-auto">
            <div className={`relative h-16 w-full overflow-hidden ${isDark ? 'bg-[#111111]' : 'bg-[#f4efe4]'}`}>
                <svg className="absolute inset-0 h-full w-full" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="none">
                    <defs>
                        <pattern id="footerTrimRegister" x="0" y="0" width="40" height="64" patternUnits="userSpaceOnUse">
                            <polygon points="0,16 20,0 40,16" fill="#D4A017" opacity="0.15" />
                            <polygon points="0,16 20,32 40,16" fill="#C65D3E" opacity="0.10" />
                            <polygon points="0,48 20,32 40,48" fill="#D4A017" opacity="0.12" />
                            <polygon points="0,48 20,64 40,48" fill="#C65D3E" opacity="0.08" />
                            <line x1="0" y1="0" x2="40" y2="0" stroke="#D4A017" strokeWidth="0.5" opacity="0.2" />
                            <line x1="0" y1="64" x2="40" y2="64" stroke="#D4A017" strokeWidth="0.5" opacity="0.2" />
                        </pattern>
                    </defs>
                    <rect width="100%" height="100%" fill="url(#footerTrimRegister)" />
                </svg>
            </div>
            <div className={`border-t pt-14 pb-10 ${tokens.navBorder} ${tokens.bg}`}>
                <div className="mx-auto max-w-[1400px] px-6 md:px-16">
                    <div className="mx-auto max-w-xl text-center">
                        <h3 className={`mb-2 font-serif text-xl font-bold md:text-2xl ${tokens.text}`}>Stay in the Loop</h3>
                        <p className={`mb-6 text-[14px] ${tokens.textMuted}`}>Events, culture, and community — straight to your inbox.</p>
                        <form className="flex flex-col gap-3 sm:flex-row">
                            <input
                                type="email"
                                aria-label="Email address"
                                placeholder="your@email.com"
                                className={`flex-1 rounded-full border px-5 py-3 text-[14px] outline-none transition-colors focus:border-[var(--color-gold)]/40 ${tokens.input}`}
                            />
                            <button
                                type="submit"
                                className="cursor-pointer whitespace-nowrap rounded-full border-none bg-[var(--color-gold)] px-7 py-3 text-[13px] font-bold tracking-[1.5px] text-[#1A1A1A] transition-colors hover:bg-[#F5A623]"
                            >
                                SUBSCRIBE
                            </button>
                        </form>
                    </div>
                </div>
            </div>
            <div className={`border-t py-10 ${tokens.navBorder} ${tokens.bg}`}>
                <div className="mx-auto max-w-[1400px] px-6 md:px-16">
                    <div className="flex flex-col items-center justify-between gap-8 md:flex-row">
                        <Link href="/" aria-label={wordmark} className="inline-flex items-center opacity-80 transition-opacity hover:opacity-100">
                            <Image src="/logo.svg" alt="" width={108} height={45} className="block" />
                        </Link>
                        <div className="flex items-center gap-5">
                            <a href="#" aria-label="Instagram" className={`${tokens.textSubtle} transition-colors hover:text-[var(--color-gold)]`}>
                                <IconInstagram className="w-[18px] h-[18px]" />
                            </a>
                            <a href="#" aria-label="Facebook" className={`${tokens.textSubtle} transition-colors hover:text-[var(--color-gold)]`}>
                                <IconFacebook className="w-[18px] h-[18px]" />
                            </a>
                            <a href="#" aria-label="TikTok" className={`${tokens.textSubtle} transition-colors hover:text-[var(--color-gold)]`}>
                                <IconTikTok className="w-[18px] h-[18px]" />
                            </a>
                            <a href="#" aria-label="WhatsApp" className={`${tokens.textSubtle} transition-colors hover:text-[var(--color-gold)]`}>
                                <IconWhatsApp className="w-[18px] h-[18px]" />
                            </a>
                        </div>
                        <div className="flex flex-col items-center gap-1 md:items-end">
                            <span className={`text-[13px] ${tokens.textMuted}`}>
                                &copy; {new Date().getFullYear()} AfroUrban. All rights reserved.
                            </span>
                            <span className={`text-[10px] font-semibold uppercase tracking-[0.18em] ${tokens.textSubtle}`} data-testid="release-id">
                                Release {releaseId}
                            </span>
                        </div>
                    </div>
                    <nav aria-label="Legal" className="mt-8">
                        <ul className="site-footer-legal">
                            {legalNavigation.map((link) => (
                                <li key={link.slug}>
                                    <Link href={link.href} className={`${tokens.textSubtle} transition-colors hover:text-[var(--color-gold)]`}>
                                        {link.label}
                                    </Link>
                                </li>
                            ))}
                        </ul>
                    </nav>
                </div>
            </div>
            <div className="relative h-[6px] w-full overflow-hidden bg-[var(--color-gold)]">
                <svg className="absolute inset-0 h-full w-full" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="none">
                    <defs>
                        <pattern id="trimBottomRegister" x="0" y="0" width="12" height="6" patternUnits="userSpaceOnUse">
                            <polygon points="0,6 6,0 12,6" fill="rgba(0,0,0,0.25)" />
                        </pattern>
                    </defs>
                    <rect width="100%" height="100%" fill="url(#trimBottomRegister)" />
                </svg>
            </div>
        </footer>
    );
}

export function PageShell({
    children,
    navigationItems = getVisibleNavigationItems(),
    wordmark = siteShell.wordmark,
    releaseId = 'dev',
}: PageShellProps) {
    const [isDark, setIsDark] = useState(siteShell.theme === 'dark');
    const themeTokens = getThemeTokens(isDark);
    const { status } = useSession();

    return (
        <div className={`relative min-h-screen isolate flex flex-col overflow-x-hidden transition-colors duration-300 ${themeTokens.bg} ${themeTokens.text}`} data-theme={isDark ? 'dark' : 'light'} >
            <a
                className={`absolute top-[var(--space-sm)] left-[var(--space-default)] z-20 -translate-y-[200%] rounded-full border px-[var(--space-default)] py-[var(--space-sm)] text-[0.78rem] font-bold uppercase tracking-[0.18em] transition-transform focus-visible:translate-y-0 ${isDark ? 'border-white/[0.14] bg-[rgba(17,17,17,0.96)] text-white' : 'border-[#1A1A1A]/15 bg-white/95 text-[#1A1A1A]'
                    }`}
                href="#main-content"
            >
                Skip to content
            </a>
            <div className="absolute inset-0 pointer-events-none overflow-hidden" style={{ zIndex: -1 }} aria-hidden="true">
                <svg className="w-full h-full" xmlns="http://www.w3.org/2000/svg">
                    <defs>
                        <pattern id="africanBgRegister" width="240" height="240" patternUnits="userSpaceOnUse">
                            {[[0, 0], [240, 0], [0, 240], [240, 240]].map(([cx, cy]) => (
                                <g key={`d-${cx}-${cy}`} fill="none" stroke={isDark ? "white" : "#1A1A1A"} strokeWidth="0.5" opacity={isDark ? "0.045" : "0.05"}>
                                    <path d={`M${cx},${cy - 14}L${cx + 14},${cy} ${cx},${cy + 14} ${cx - 14},${cy}Z`} />
                                    <path d={`M${cx},${cy - 7}L${cx + 7},${cy} ${cx},${cy + 7} ${cx - 7},${cy}Z`} />
                                </g>
                            ))}
                            <g fill="none" stroke={isDark ? "white" : "#1A1A1A"} strokeWidth="0.5" opacity={isDark ? "0.03" : "0.035"}>
                                <path d="M120,106L134,120 120,134 106,120Z" />
                                <path d="M120,113L127,120 120,127 113,120Z" />
                            </g>
                            {[[120, 0], [0, 120], [240, 120], [120, 240]].map(([cx, cy]) => (
                                <g key={`t-${cx}-${cy}`}>
                                    <circle cx={cx} cy={cy} r="4.5" fill="none" stroke={isDark ? "white" : "#1A1A1A"} strokeWidth="0.5" opacity={isDark ? "0.04" : "0.045"} />
                                    <circle cx={cx} cy={cy} r="1.5" fill={isDark ? "white" : "#1A1A1A"} opacity={isDark ? "0.04" : "0.045"} />
                                </g>
                            ))}
                        </pattern>
                    </defs>
                    <rect width="100%" height="100%" fill="url(#africanBgRegister)" />
                </svg>
            </div>

            <SiteNavigation
                items={navigationItems}
                wordmark={wordmark}
                isDark={isDark}
                tokens={themeTokens}
                onToggleTheme={() => setIsDark((currentValue) => !currentValue)}
                isAuthenticated={status === 'authenticated'}
                onSignOut={() => void signOut({ redirectTo: '/' })}
            />

            <main className="relative z-[1] min-[900px]:pt-[var(--space-4xl)]" id="main-content" style={pageShellMainStyle}>
                <div className="mx-auto w-full max-w-[1400px] px-[var(--space-default)]">{children}</div>
            </main>
            <SiteFooter wordmark={wordmark} tokens={themeTokens} isDark={isDark} releaseId={releaseId} />
        </div>
    );
}
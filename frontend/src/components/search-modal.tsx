'use client';

import { useState } from 'react';

import type { ThemeTokens } from '@/lib/site-config';

type SearchModalProps = {
    isOpen: boolean;
    isDark: boolean;
    tokens: ThemeTokens;
    onClose: () => void;
};

function SearchIcon({ className = '' }: { className?: string }) {
    return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className={className}>
            <circle cx="11" cy="11" r="7" />
            <path d="m20 20-3.5-3.5" />
        </svg>
    );
}

function CloseIcon({ className = '' }: { className?: string }) {
    return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" className={className}>
            <path d="M18 6 6 18" />
            <path d="m6 6 12 12" />
        </svg>
    );
}

export function SearchModal({ isOpen, isDark, tokens, onClose }: SearchModalProps) {
    const [searchQuery, setSearchQuery] = useState('');

    function handleClose() {
        setSearchQuery('');
        onClose();
    }

    if (!isOpen) {
        return null;
    }

    return (
        <div className="fixed inset-0 z-[60] flex flex-col" role="dialog" aria-label="Search">
            <div className={`absolute inset-0 ${isDark ? 'bg-[#0e0e0e]/97' : 'bg-white/97'} backdrop-blur-xl`} onClick={handleClose} />
            <div className="relative z-10 flex h-full flex-col">
                <div className="mx-auto flex h-16 w-full max-w-[1400px] items-center justify-between px-6 md:px-16">
                    <span className={`text-[12px] font-medium tracking-[2px] ${tokens.textSubtle}`}>SEARCH</span>
                    <button
                        type="button"
                        onClick={handleClose}
                        className={`-mr-2 cursor-pointer border-none bg-transparent p-2 transition-colors ${tokens.textMuted} hover:text-[var(--color-gold)]`}
                        aria-label="Close search"
                    >
                        <CloseIcon className="h-6 w-6" />
                    </button>
                </div>
                <div className="flex flex-1 items-start justify-center px-6 pt-[15vh] md:px-16 md:pt-[20vh]">
                    <div className="w-full max-w-2xl">
                        <div className="relative">
                            <SearchIcon className={`pointer-events-none absolute top-1/2 left-0 h-[22px] w-[22px] -translate-y-1/2 ${tokens.textSubtle}`} />
                            <input
                                type="text"
                                value={searchQuery}
                                onChange={(event) => setSearchQuery(event.target.value)}
                                placeholder="Search stories, events, organizations..."
                                autoFocus
                                className={`w-full border-none bg-transparent pb-4 pl-10 text-2xl font-light outline-none md:text-3xl ${tokens.text} ${isDark ? 'placeholder:text-white/20' : 'placeholder:text-[#1A1A1A]/20'
                                    } caret-[var(--color-gold)]`}
                                style={{ borderBottom: `1px solid ${isDark ? 'rgba(255,255,255,0.08)' : 'rgba(0,0,0,0.08)'}` }}
                                onKeyDown={(event) => {
                                    if (event.key === 'Escape') {
                                        handleClose();
                                    }
                                }}
                            />
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}
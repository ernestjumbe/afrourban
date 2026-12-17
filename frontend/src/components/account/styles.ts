import { getThemeTokens, siteShell } from '@/lib/site-config';

/** Theme tokens for account surfaces (dark-first, matching the page shell default). */
export const accountTokens = getThemeTokens(siteShell.theme === 'dark');

export type ButtonVariant = 'primary' | 'secondary' | 'danger';

const buttonBase =
    'inline-flex h-11 items-center justify-center gap-2 rounded-full px-6 text-[12px] font-bold uppercase tracking-[1.5px] transition-colors duration-200 disabled:cursor-not-allowed disabled:opacity-50';

const buttonVariants: Record<ButtonVariant, string> = {
    primary:
        'border border-[var(--color-gold)] bg-[var(--color-gold)] text-[#1a1a1a] hover:bg-[var(--color-gold-light)] disabled:hover:bg-[var(--color-gold)]',
    secondary: `border ${accountTokens.borderStrong} bg-transparent ${accountTokens.text} hover:border-[var(--color-gold)]/50`,
    danger: 'border border-[var(--color-terracotta)]/60 bg-transparent text-[var(--color-terracotta)] hover:bg-[var(--color-terracotta)] hover:text-white disabled:hover:bg-transparent disabled:hover:text-[var(--color-terracotta)]',
};

/** Design 4 button classes (see guide/examples/system/buttons.tsx). */
export function buttonClassName(variant: ButtonVariant = 'primary'): string {
    return `${buttonBase} ${buttonVariants[variant]}`;
}

/** Uppercase tracked sans label, as used by the auth forms. */
export const fieldLabelClassName = `text-[11px] font-bold uppercase tracking-[1.5px] ${accountTokens.textMuted}`;

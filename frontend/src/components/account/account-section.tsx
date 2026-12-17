import { useId, type ReactNode } from 'react';

import { accountTokens } from './styles';

export type AccountSectionProps = {
    title: string;
    description?: string;
    children: ReactNode;
};

/** Titled settings-form group shared by the account editing pages (COMPONENT_GUIDE "Long Settings Form"). */
export function AccountSection({ title, description, children }: AccountSectionProps) {
    const headingId = useId();

    return (
        <section
            aria-labelledby={headingId}
            className={`rounded-[24px] border ${accountTokens.border} ${accountTokens.cardBg} p-6 md:p-8`}
        >
            <header className="mb-6 max-w-2xl">
                <h2
                    id={headingId}
                    className={`m-0 font-[family-name:var(--font-display)] text-[26px] font-bold leading-[1.1] tracking-[-0.3px] md:text-[30px] ${accountTokens.text}`}
                >
                    {title}
                </h2>
                {description ? (
                    <p className={`mt-2 mb-0 text-[14px] leading-6 ${accountTokens.textMuted}`}>{description}</p>
                ) : null}
            </header>
            {children}
        </section>
    );
}

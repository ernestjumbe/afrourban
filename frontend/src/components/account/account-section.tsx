import { useId, type ReactNode } from 'react';

import { displayFontClass } from '@/lib/display-font';

export type AccountSectionProps = {
    title: string;
    description?: string;
    children: ReactNode;
};

/** Titled settings group shared by the account editing pages. */
export function AccountSection({ title, description, children }: AccountSectionProps) {
    const headingId = useId();

    return (
        <section
            aria-labelledby={headingId}
            className="panel"
        >
            <header className="mb-6 max-w-2xl">
                <h2
                    id={headingId}
                    className={`heading-sm ${displayFontClass(title)}`}
                >
                    {title}
                </h2>
                {description ? (
                    <p className="reading mt-2">{description}</p>
                ) : null}
            </header>
            {children}
        </section>
    );
}

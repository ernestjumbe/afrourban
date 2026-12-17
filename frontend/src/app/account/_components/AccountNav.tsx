import Link from 'next/link';

import { accountSections, isActiveSection } from '../_lib/sections';

type AccountNavProps = {
    pathname: string;
};

/** Section navigation for `/account`: uppercase tracked links, gold underline on the active section. */
export function AccountNav({ pathname }: AccountNavProps) {
    return (
        <nav aria-label="Account sections" className="border-b border-white/[0.08]">
            <ul className="flex list-none gap-8 overflow-x-auto p-0">
                {accountSections.map((section) => {
                    const active = isActiveSection(pathname, section.href);

                    return (
                        <li key={section.href}>
                            <Link
                                href={section.href}
                                aria-current={active ? 'page' : undefined}
                                className={`inline-flex border-b-2 pb-3 text-[12px] font-medium uppercase tracking-[2px] transition-colors hover:text-[var(--color-gold-light)] ${
                                    active ? 'border-[var(--color-gold)] text-[var(--color-gold)]' : 'border-transparent text-white/55'
                                }`}
                            >
                                {section.label}
                            </Link>
                        </li>
                    );
                })}
            </ul>
        </nav>
    );
}

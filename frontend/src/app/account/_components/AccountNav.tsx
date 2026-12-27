import Link from 'next/link';

import { accountSections, isActiveSection } from '../_lib/sections';

type AccountNavProps = {
    pathname: string;
    isStaff?: boolean;
};

/** Links between the parts of `/account`; the current one is underlined. */
export function AccountNav({ pathname, isStaff = false }: AccountNavProps) {
    return (
        <nav aria-label="Account sections" className="account-nav">
            <ul>
                {accountSections.filter((section) => !isStaff || !section.isForMembers).map((section) => {
                    const active = isActiveSection(pathname, section.href);

                    return (
                        <li key={section.href}>
                            <Link
                                href={section.href}
                                aria-current={active ? 'page' : undefined}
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

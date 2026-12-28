'use client';

import { useEffect, useRef } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';

import { accountSections, isActiveSection } from '../_lib/sections';

type AccountNavProps = {
    isStaff?: boolean;
};

/**
 * Links between the parts of `/account`; the current one is underlined. On a
 * phone they are one row that scrolls sideways.
 *
 * `'use client'` boundary: brings the current link into view. A layout stays
 * when someone goes to another page, so the path is read here too.
 */
export function AccountNav({ isStaff = false }: AccountNavProps) {
    const pathname = usePathname();
    const list = useRef<HTMLUListElement>(null);

    // In the middle, so that the links on both sides show that there are more. Not `scrollIntoView`, which also moves the page.
    useEffect(() => {
        const current = list.current?.querySelector<HTMLElement>('[aria-current]');

        if (list.current && current) {
            list.current.scrollLeft = current.offsetLeft - (list.current.clientWidth - current.offsetWidth) / 2;
        }
    }, [pathname]);

    return (
        <nav aria-label="Account sections" className="account-nav">
            <ul ref={list}>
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

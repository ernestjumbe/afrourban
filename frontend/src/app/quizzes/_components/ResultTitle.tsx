'use client';

import { useEffect, useRef, type ReactNode } from 'react';

import { takeFinished } from '../_lib/just-finished';

/** The score. It replaces the last question in place, so it takes focus then and is read out. */
export function ResultTitle({ attemptId, children }: { attemptId: number; children: ReactNode }) {
    const ref = useRef<HTMLHeadingElement>(null);

    useEffect(() => {
        if (takeFinished(attemptId)) {
            window.scrollTo(0, 0);
            ref.current?.focus({ preventScroll: true });
        }
    }, [attemptId]);

    return (
        <h1 ref={ref} tabIndex={-1} className="title">
            {children}
        </h1>
    );
}

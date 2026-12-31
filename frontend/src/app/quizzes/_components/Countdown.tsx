'use client';

import { useEffect, useState } from 'react';

/** From here on the countdown stands out. */
const LOW_SECONDS = 5;

export function secondsUntil(endsAt: number): number {
    return Math.max(0, Math.ceil((endsAt - Date.now()) / 1000));
}

/** Whole seconds until `endsAt`. While `endsAt` is null, as in the first render, it stays at `initial`. */
export function useSecondsLeft(endsAt: number | null, initial: number): number {
    const [left, setLeft] = useState(initial);

    useEffect(() => {
        if (endsAt === null) {
            return;
        }

        // Read the clock each time: browsers slow down timers in background tabs.
        const tick = setInterval(() => setLeft(secondsUntil(endsAt)), 250);

        return () => clearInterval(tick);
    }, [endsAt]);

    return left;
}

type ClockProps = {
    left: number;
    /** Seconds the question started with, for the bar. */
    limit: number;
    /** Seconds there were when this clock appeared. */
    initial: number;
};

/** The time left as a number and a bar. */
export function Clock({ left, limit, initial }: ClockProps) {
    const isLow = left <= LOW_SECONDS;

    return (
        <>
            <span role="timer" className={`quiz-play__time ${isLow ? 'is-low' : ''}`}>
                {left === 0 ? 'Time is up' : `${left} ${left === 1 ? 'second' : 'seconds'} left`}
            </span>
            <span aria-hidden="true" className={`quiz-play__bar ${isLow ? 'is-low' : ''}`}>
                <span style={{ transform: `scaleX(${limit > 0 ? Math.min(1, left / limit) : 0})` }} />
            </span>
            <span aria-live="polite" className="sr-only">
                {initial > 10 && left <= 10 && left > 0 ? '10 seconds left' : ''}
            </span>
        </>
    );
}

type CountdownProps = {
    endsAt: number;
    /** Seconds there were when the question came. */
    seconds: number;
    limit: number;
    onTimeUp: () => void;
};

/** Counts down to `endsAt`, then calls `onTimeUp`. */
export function Countdown({ endsAt, seconds, limit, onTimeUp }: CountdownProps) {
    const left = useSecondsLeft(endsAt, seconds);

    useEffect(() => {
        const timeUp = setTimeout(onTimeUp, endsAt - Date.now());

        return () => clearTimeout(timeUp);
    }, [endsAt, onTimeUp]);

    return <Clock left={left} limit={limit} initial={seconds} />;
}

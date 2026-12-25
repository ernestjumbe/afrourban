/** The attempt that ended on this page a moment ago, if any. Lives in the browser only. */
let finishedId: number | null = null;

export function markFinished(attemptId: number): void {
    finishedId = attemptId;
}

/** True once for an attempt that has just ended, and false when its result is opened later. */
export function takeFinished(attemptId: number): boolean {
    const isMatch = finishedId === attemptId;

    if (isMatch) {
        finishedId = null;
    }

    return isMatch;
}

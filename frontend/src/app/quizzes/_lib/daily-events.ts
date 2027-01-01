import { getReservedServerConfig } from '@/lib/env';
import { parseId } from '@/lib/parse-id';

/**
 * Totals for the question of the day. Server only. Django adds one to a number
 * for that day and keeps nothing about the visitor, so never send anything else.
 */

const REQUEST_TIMEOUT_MS = 5_000;

/** Count one event. Never throws: a lost count must not get in anyone's way. */
export async function countDailyEvent(questionId: unknown, event: 'shown' | 'signed_up'): Promise<void> {
    const id = parseId(questionId);

    if (!id) {
        return;
    }

    try {
        const { apiUrl } = getReservedServerConfig();

        if (!apiUrl) {
            return;
        }

        await fetch(`${apiUrl}/quizzes/question-of-the-day/events/`, {
            method: 'POST',
            headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
            body: JSON.stringify({ question_id: id, event }),
            cache: 'no-store',
            signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
        });
    } catch {
        // Not worth an error for the visitor.
    }
}

'use client';

import { useRouter } from 'next/navigation';

import type { RunGameAction } from '../_lib/action-result';
import { leaveGameAction } from '../actions';
import { ConfirmAction } from './ConfirmAction';

type LeaveGameProps = { code: string; quizId: number; body: string; run: RunGameAction };

export function LeaveGame({ code, quizId, body, run }: LeaveGameProps) {
    const router = useRouter();

    return (
        <ConfirmAction
            label="Leave game"
            body={body}
            confirmLabel="Yes, leave the game"
            onConfirm={async () => {
                const result = await run(() => leaveGameAction(code), { isLast: true });

                if (result.ok) {
                    router.push(`/quizzes/${quizId}`);
                }

                return result;
            }}
        />
    );
}

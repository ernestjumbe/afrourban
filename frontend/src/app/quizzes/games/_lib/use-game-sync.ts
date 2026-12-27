'use client';

import { useEffect, useState, useSyncExternalStore } from 'react';

import type { LoadInTurn, RunGameAction } from './action-result';
import { GameSyncer, type GameSnapshot } from './game-syncer';
import type { GameState } from './schemas';

/** Keeps the game up to date while the page is open. `initial` only counts on the first render. */
export function useGameSync(initial: GameState): GameSnapshot & { run: RunGameAction; load: LoadInTurn } {
    const [syncer] = useState(() => new GameSyncer(initial, { onLost: () => window.location.reload() }));
    const snapshot = useSyncExternalStore(syncer.subscribe, syncer.getSnapshot, syncer.getSnapshot);

    useEffect(() => {
        syncer.start();

        return syncer.stop;
    }, [syncer]);

    return { ...snapshot, run: syncer.run, load: syncer.load };
}

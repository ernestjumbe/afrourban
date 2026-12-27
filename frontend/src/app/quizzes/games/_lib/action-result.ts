import type { GameState } from './schemas';

/** What a game's server action answers. `state` is null when Django has nothing new to show, as after a report. */
export type GameActionResult = { ok: true; state: GameState | null } | { ok: false; message: string; code?: string };

/** A request that is not about the game's state, such as the list of followers, and did not work. */
export type RequestFailure = { ok: false; message: string };

/** Sends any other request in turn with the syncs and actions, and returns what it answers. */
export type LoadInTurn = <T extends { ok: true }>(request: () => Promise<T | RequestFailure>) => Promise<T | RequestFailure>;

/**
 * Sends a server action in turn with the syncs and shows the state it returns.
 * `isLast` stops the syncs when the action succeeds: use it for leaving.
 */
export type RunGameAction = (action: () => Promise<GameActionResult>, options?: { isLast?: boolean }) => Promise<GameActionResult>;

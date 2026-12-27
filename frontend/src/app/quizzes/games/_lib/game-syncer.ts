import type { GameActionResult, LoadInTurn } from './action-result';
import { gamePath } from './game-code';
import { GameStateSchema, type GameState } from './schemas';

const LOBBY_INTERVAL_MS = 2000;
const PLAY_INTERVAL_MS = 1500;
/** Just after a phase ends, so that Django agrees that it has ended. */
const PHASE_END_MARGIN_MS = 50;
const RETRY_MS = [2000, 4000, 8000];
const CONNECTION_MESSAGE = 'We could not reach the site. Check your connection and try again.';

export type GameSnapshot = {
    state: GameState;
    /** When the countdown or question ends, on this device's clock. Null before the first sync and when nothing ends. */
    endsAt: number | null;
    /** The last sync failed. `state` is the last one that arrived. */
    isReconnecting: boolean;
};

type Options = {
    /** The player has to log in again, or is no longer in the game. Loading the page again shows which. */
    onLost: () => void;
};

function isOver(state: GameState): boolean {
    return state.phase === 'finished' || state.phase === 'closed';
}

function samePhase(a: GameState, b: GameState): boolean {
    return a.phase === b.phase && a.position === b.position;
}

/**
 * Keeps one game up to date. Syncs and server actions share one queue, because
 * two requests at once can sign the player out: Django's refresh tokens work
 * once, and production has two frontend copies that do not share the new one.
 * A request that has started is never cancelled, for the same reason.
 */
export class GameSyncer {
    private snapshot: GameSnapshot;
    private readonly listeners = new Set<() => void>();
    private queue: Promise<unknown> = Promise.resolve();
    private timer: ReturnType<typeof setTimeout> | undefined;
    private isRunning = false;
    private isSyncQueued = false;
    private failures = 0;

    constructor(
        initial: GameState,
        private readonly options: Options,
    ) {
        this.snapshot = { state: initial, endsAt: null, isReconnecting: false };
    }

    getSnapshot = (): GameSnapshot => this.snapshot;

    subscribe = (listener: () => void): (() => void) => {
        this.listeners.add(listener);

        return () => this.listeners.delete(listener);
    };

    start = (): void => {
        if (this.isRunning || isOver(this.snapshot.state)) {
            return;
        }

        this.isRunning = true;
        this.receive(this.snapshot.state);
        document.addEventListener('visibilitychange', this.onVisibilityChange);
        void this.sync();
    };

    stop = (): void => {
        this.isRunning = false;
        clearTimeout(this.timer);
        document.removeEventListener('visibilitychange', this.onVisibilityChange);
    };

    run = (action: () => Promise<GameActionResult>, { isLast = false } = {}): Promise<GameActionResult> =>
        this.enqueue(async () => {
            clearTimeout(this.timer);

            let result: GameActionResult;

            try {
                result = await action();
            } catch {
                result = { ok: false, message: CONNECTION_MESSAGE };
            }

            if (result.ok && isLast) {
                this.stop();
            } else if (result.ok && result.state) {
                this.receive(result.state);
                this.schedule();
            } else {
                // Refused, or nothing to show: find out where the game is now.
                this.schedule(0);
            }

            return result;
        });

    /** Works after the game too: the syncs have stopped then, but the queue has not. */
    load: LoadInTurn = (request) =>
        this.enqueue(async () => {
            try {
                return await request();
            } catch {
                return { ok: false, message: CONNECTION_MESSAGE };
            }
        });

    private onVisibilityChange = (): void => {
        if (document.visibilityState === 'visible') {
            void this.sync();
        }
    };

    private enqueue<T>(task: () => Promise<T>): Promise<T> {
        const result = this.queue.then(task);
        this.queue = result.catch(() => undefined);

        return result;
    }

    private sync(): Promise<void> {
        // One that still waits its turn will do.
        if (this.isSyncQueued) {
            return Promise.resolve();
        }

        this.isSyncQueued = true;

        return this.enqueue(async () => {
            this.isSyncQueued = false;

            if (!this.isRunning) {
                return;
            }

            clearTimeout(this.timer);

            const outcome = await this.fetchState();

            if (!this.isRunning) {
                return;
            }

            if (outcome === 'lost') {
                this.stop();
                this.options.onLost();
            } else if (outcome === 'failed') {
                this.update({ ...this.snapshot, isReconnecting: true });
                this.schedule(RETRY_MS[Math.min(this.failures, RETRY_MS.length - 1)]);
                this.failures += 1;
            } else {
                this.receive(outcome);
                this.schedule();
            }
        });
    }

    private async fetchState(): Promise<GameState | 'lost' | 'failed'> {
        try {
            // A redirect goes to the login or the new terms, so it must not be followed here.
            const response = await fetch(`${gamePath(this.snapshot.state.code)}/sync`, { method: 'POST', redirect: 'manual' });

            if (response.type === 'opaqueredirect' || [401, 403, 404, 409].includes(response.status)) {
                return 'lost';
            }

            const parsed = response.ok ? GameStateSchema.safeParse(await response.json()) : null;

            return parsed?.success ? parsed.data : 'failed';
        } catch {
            return 'failed';
        }
    }

    private receive(state: GameState): void {
        const previous = this.snapshot;
        let endsAt = state.phase_ends_in_ms === null ? null : Date.now() + state.phase_ends_in_ms;

        // Every answer took some time to arrive, so the earliest estimate is the closest one.
        if (endsAt !== null && previous.endsAt !== null && samePhase(previous.state, state)) {
            endsAt = Math.min(endsAt, previous.endsAt);
        }

        this.failures = 0;
        this.update({ state, endsAt, isReconnecting: false });

        if (isOver(state)) {
            this.stop();
        }
    }

    private update(snapshot: GameSnapshot): void {
        this.snapshot = snapshot;
        this.listeners.forEach((listener) => listener());
    }

    private schedule(delay = this.nextDelay()): void {
        clearTimeout(this.timer);

        if (this.isRunning) {
            this.timer = setTimeout(() => void this.sync(), delay);
        }
    }

    private nextDelay(): number {
        const { state, endsAt } = this.snapshot;
        const interval = state.phase === 'lobby' ? LOBBY_INTERVAL_MS : PLAY_INTERVAL_MS;
        const untilEnd = endsAt === null ? 0 : endsAt - Date.now() + PHASE_END_MARGIN_MS;

        return untilEnd > 0 ? Math.min(interval, untilEnd) : interval;
    }
}

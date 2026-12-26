import type { RunGameAction } from '../_lib/action-result';
import type { GamePlayer } from '../_lib/schemas';
import { reportNameAction } from '../actions';
import { ActionButton } from './ActionButton';

export const REPORT_TEXT = 'Is a name offensive? A report goes to our staff. The player is not told.';

type ReportNameProps = { code: string; player: GamePlayer; run: RunGameAction };

/** The host tells staff about an offensive name. Show `REPORT_TEXT` beside it. */
export function ReportName({ code, player, run }: ReportNameProps) {
    return (
        <ActionButton
            label="Report name"
            about={player.name}
            onPress={() => run(() => reportNameAction(code, player.id))}
            doneMessage="Thank you. We will look at this name."
        />
    );
}

/** After a game: one button for all names, so that the rows of the ranking stay even. */
export function ReportNames({ code, players, run }: { code: string; players: GamePlayer[]; run: RunGameAction }) {
    return (
        <details className="start-again">
            <summary className="btn btn-line">Report a name</summary>
            <p className="reading">{REPORT_TEXT}</p>
            <ul className="game-report-list">
                {players.map((player) => (
                    <li key={player.id}>
                        <span>{player.name}</span>
                        <ReportName code={code} player={player} run={run} />
                    </li>
                ))}
            </ul>
        </details>
    );
}

import type { GameActionResult } from '../_lib/action-result';
import { ActionButton } from './ActionButton';

type ConfirmActionProps = {
    label: string;
    /** What happens, or what is lost. */
    body: string;
    confirmLabel: string;
    onConfirm: () => Promise<GameActionResult>;
};

/** A button that first says what it does and then asks to go ahead. */
export function ConfirmAction({ label, body, confirmLabel, onConfirm }: ConfirmActionProps) {
    return (
        <details className="start-again">
            <summary className="btn btn-line">{label}</summary>
            <p className="reading">{body}</p>
            <ActionButton label={confirmLabel} onPress={onConfirm} />
        </details>
    );
}

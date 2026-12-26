'use client';

import { useActionState, useState } from 'react';

import { FormMessage } from '@/components/account/form-message';
import { initialFormState } from '@/lib/forms/form-state';

import { openGameAction } from '../../games/actions';

export function CodeForm() {
    const [state, formAction, isPending] = useActionState(openGameAction, initialFormState);
    // React empties a form after its action. Someone with one wrong letter should not type all six again.
    const [code, setCode] = useState('');

    return (
        <form action={formAction} className="game-code-form">
            <div className="registration-field">
                <label htmlFor="game-code" className="registration-field__label">
                    Game code
                </label>
                <div className="registration-input-shell">
                    <input
                        id="game-code"
                        name="code"
                        value={code}
                        onChange={(event) => setCode(event.target.value)}
                        required
                        // Room for spaces and hyphens.
                        maxLength={20}
                        autoCapitalize="characters"
                        autoComplete="off"
                        autoCorrect="off"
                        spellCheck={false}
                        aria-describedby="game-code-help"
                        className="registration-input"
                    />
                </div>
                <p id="game-code-help" className="reading">
                    Six letters and numbers, such as K7MPQ4. The host sees it in the game.
                </p>
            </div>
            <FormMessage status={state.status} message={state.message} />
            <button type="submit" disabled={isPending} className="btn">
                {isPending ? 'Looking…' : 'Find the game'}
            </button>
        </form>
    );
}

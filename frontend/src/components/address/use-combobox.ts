import { useEffect, useRef, useState, type KeyboardEvent } from 'react';

/** No choice is marked. */
const NONE = -1;

/**
 * What to tell people. What is shown stays until they type again, because it says
 * what to do next. Anything else is plain to see, so only screen readers are told.
 */
export type ComboboxMessage = { text: string; isShown?: boolean };

export type SearchAnswer<T> = { choices: T[]; message: ComboboxMessage };

type ComboboxOptions<T> = {
    id: string;
    initialText?: string;
    /** The text in the field is a choice, so there is nothing to look for. */
    isChosen: boolean;
    minLength: number;
    pauseMs: number;
    /** Must not reject. */
    search: (text: string) => Promise<SearchAnswer<T>>;
    /** Choices that need no search. They stand before the ones that were found. */
    instant?: (text: string) => T[];
    /** Mark a choice by itself when it is the only one. */
    marksOnlyChoice?: boolean;
    textOf: (choice: T) => string;
    onType: (text: string) => void;
    /** Returns what to say about it, if anything. */
    onChoose: (choice: T) => ComboboxMessage | void;
};

const SILENT: ComboboxMessage = { text: '' };

/** A quick answer needs no message, which would only flicker. */
const SLOW_MS = 500;

/**
 * The behaviour of a text field that offers choices as someone types: the town
 * and the address field. The arrow keys mark a choice, Enter or Tab takes the
 * marked one, and Escape closes the list. Nothing is chosen that the person did
 * not mark or press.
 */
export function useCombobox<T>({
    id,
    initialText = '',
    isChosen,
    minLength,
    pauseMs,
    search,
    instant = () => [],
    marksOnlyChoice = false,
    textOf,
    onType,
    onChoose,
}: ComboboxOptions<T>) {
    const [text, setText] = useState(initialText);
    const [found, setFound] = useState<T[]>([]);
    const [active, setActive] = useState(NONE);
    const [isOpen, setIsOpen] = useState(false);
    const [message, setMessage] = useState(SILENT);
    const [isSlow, setIsSlow] = useState(false);
    const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
    const slowTimer = useRef<ReturnType<typeof setTimeout>>(undefined);
    // Only the answer to the latest request counts; leaving the field counts as a newer one.
    const latest = useRef(0);

    const listId = `${id}-list`;
    const optionId = (index: number) => `${listId}-${index}`;
    const activeId = isOpen && active !== NONE ? optionId(active) : undefined;
    const choices = [...instant(text), ...found];
    // An open list would move away under the finger, so then only screen readers are told.
    const shown: ComboboxMessage = isSlow ? { text: 'Searching…', isShown: !isOpen } : message;

    function cancel() {
        clearTimeout(timer.current);
        clearTimeout(slowTimer.current);
        setIsSlow(false);
        latest.current += 1;
    }

    useEffect(
        () => () => {
            clearTimeout(timer.current);
            clearTimeout(slowTimer.current);
        },
        [],
    );

    // The list can be longer than its box, so keep the marked choice in sight. jsdom cannot scroll.
    useEffect(() => {
        if (activeId) {
            document.getElementById(activeId)?.scrollIntoView?.({ block: 'nearest' });
        }
    }, [activeId]);

    function close() {
        cancel();
        setIsOpen(false);
        setMessage((current) => (current.isShown ? current : SILENT));
    }

    async function load(value: string, request: number) {
        slowTimer.current = setTimeout(() => setIsSlow(true), SLOW_MS);
        const answer = await search(value);

        if (request !== latest.current) {
            return;
        }

        clearTimeout(slowTimer.current);
        setIsSlow(false);

        const count = instant(value).length + answer.choices.length;

        setFound(answer.choices);
        setIsOpen(count > 0);
        setMessage(answer.message);

        if (marksOnlyChoice && count === 1) {
            setActive(0);
        }
    }

    function offer(value: string) {
        cancel();
        const request = latest.current;

        setFound([]);
        setActive(NONE);
        setIsOpen(instant(value).length > 0);

        if (value.trim().length >= minLength) {
            timer.current = setTimeout(() => void load(value, request), pauseMs);
        }
    }

    function type(value: string) {
        setText(value);
        setMessage(SILENT);
        onType(value);
        offer(value);
    }

    function choose(choice: T) {
        cancel();
        setIsOpen(false);
        setText(textOf(choice));
        setMessage(onChoose(choice) ?? SILENT);
    }

    function handleKey(event: KeyboardEvent) {
        if (!isOpen) {
            return;
        }

        const marked = choices[active];

        if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            const next = event.key === 'ArrowDown' ? active + 1 : active - 1;

            event.preventDefault();
            setActive(next < 0 ? choices.length - 1 : next % choices.length);
        } else if (event.key === 'Enter') {
            // Never send the form while someone is still choosing.
            event.preventDefault();

            if (marked) {
                choose(marked);
            }
        } else if (event.key === 'Tab' && !event.shiftKey && marked) {
            choose(marked);
        } else if (event.key === 'Escape') {
            event.preventDefault();
            close();
        }
    }

    return {
        choices,
        isOpen,
        message: shown,
        inputProps: {
            id,
            type: 'text',
            role: 'combobox',
            value: text,
            autoComplete: 'off',
            'aria-autocomplete': 'list',
            'aria-expanded': isOpen,
            'aria-controls': listId,
            'aria-activedescendant': activeId,
            onChange: (event: { target: { value: string } }) => type(event.target.value),
            onFocus: () => (isChosen ? undefined : offer(text)),
            onBlur: close,
            onKeyDown: handleKey,
        } as const,
        listProps: { id: listId, role: 'listbox', className: 'place-picker__list', hidden: !isOpen } as const,
        optionProps: (index: number) =>
            ({
                id: optionId(index),
                role: 'option',
                'aria-selected': index === active,
                className: 'place-picker__option',
                // Keep the focus in the field, or it would close the list before the click.
                onMouseDown: (event: { preventDefault: () => void }) => event.preventDefault(),
                onClick: () => {
                    const choice = choices[index];

                    if (choice) {
                        choose(choice);
                    }
                },
            }) as const,
        statusProps: {
            role: 'status',
            className: shown.isShown ? 'registration-field__hint' : 'sr-only',
        } as const,
    };
}

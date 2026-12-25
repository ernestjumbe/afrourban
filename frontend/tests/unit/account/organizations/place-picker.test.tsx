import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { PlacePicker } from '@/app/account/organizations/_components/PlacePicker';
import type { PlaceSearchResult } from '@/app/account/organizations/_lib/types';

afterEach(cleanup);

const london = { id: 1, label: 'London, England, United Kingdom' };
const ontario = { id: 2, label: 'London, Ontario, Canada' };
const found = (...places: { id: number; label: string }[]): PlaceSearchResult => ({ ok: true, places });

function setup(search = vi.fn(async (_text: string) => found(london, ontario)), initial = { id: '', label: '' }) {
    render(
        <form>
            <label htmlFor="town">Town</label>
            <PlacePicker id="town" initialId={initial.id} initialLabel={initial.label} hasError={false} search={search} />
            <button type="button">After</button>
        </form>,
    );

    return { user: userEvent.setup(), search, field: screen.getByRole('combobox', { name: 'Town' }) };
}

const placeId = () => new FormData(document.querySelector('form')!).get('place_id');

describe('PlacePicker', () => {
    it('waits for a pause, then asks once and says how many there are', async () => {
        const { user, field, search } = setup();

        await user.type(field, 'Lond');
        expect(search).not.toHaveBeenCalled();

        expect(await screen.findAllByRole('option')).toHaveLength(2);
        expect(search.mock.calls).toEqual([['Lond']]);
        expect(screen.getByRole('status')).toHaveTextContent('2 towns found.');
        expect(field).toHaveAttribute('aria-expanded', 'true');
        expect(field).not.toHaveAttribute('aria-activedescendant');
        await user.keyboard('{ArrowDown}');
        expect(field).toHaveAttribute('aria-activedescendant', screen.getAllByRole('option')[0]!.id);
    });

    it('does not ask for one letter', async () => {
        const { user, field, search } = setup();

        await user.type(field, 'L');
        await new Promise((resolve) => setTimeout(resolve, 350));

        expect(search).not.toHaveBeenCalled();
    });

    it('chooses with the arrow keys and Enter, without sending the form', async () => {
        const { user, field } = setup();
        const submit = vi.fn((event: Event) => event.preventDefault());
        document.querySelector('form')!.addEventListener('submit', submit);

        await user.type(field, 'Lond');
        await screen.findAllByRole('option');
        await user.keyboard('{ArrowUp}{Enter}');

        expect(field).toHaveValue(ontario.label);
        expect(placeId()).toBe('2');
        expect(screen.queryByRole('option')).toBeNull();
        expect(submit).not.toHaveBeenCalled();
    });

    it('takes the marked town with Tab and moves on', async () => {
        const { user, field } = setup();

        await user.type(field, 'Lond');
        await screen.findAllByRole('option');
        await user.keyboard('{ArrowDown}');
        await user.tab();

        expect(placeId()).toBe('1');
        expect(screen.getByRole('button', { name: 'After' })).toHaveFocus();
    });

    it('picks nothing by itself when several towns match', async () => {
        const { user, field } = setup();
        const submit = vi.fn((event: Event) => event.preventDefault());
        document.querySelector('form')!.addEventListener('submit', submit);

        await user.type(field, 'Lond');
        await screen.findAllByRole('option');
        await user.keyboard('{Enter}');
        expect(submit).not.toHaveBeenCalled();
        await user.tab();

        expect(placeId()).toBe('');
        expect(field).toHaveValue('Lond');
    });

    it('marks the only town that matches', async () => {
        const { user, field } = setup(vi.fn(async (_text: string) => found(london)));

        await user.type(field, 'Lond');
        await screen.findByRole('option');
        await user.tab();

        expect(placeId()).toBe('1');
    });

    it('chooses with the mouse', async () => {
        const { user, field } = setup();

        await user.type(field, 'Lond');
        await user.click(await screen.findByRole('option', { name: ontario.label }));

        expect(field).toHaveValue(ontario.label);
        expect(placeId()).toBe('2');
    });

    it('closes with Escape and chooses nothing', async () => {
        const { user, field } = setup();

        await user.type(field, 'Lond');
        await screen.findAllByRole('option');
        await user.keyboard('{Escape}');

        expect(screen.queryByRole('option')).toBeNull();
        expect(field).toHaveValue('Lond');
        expect(placeId()).toBe('');
    });

    it('clears the chosen town when the text changes', async () => {
        const { user, field } = setup(undefined, { id: '1', label: london.label });

        expect(placeId()).toBe('1');
        await user.type(field, '{Backspace}');
        expect(placeId()).toBe('');
    });

    it('ignores an answer that arrives after a newer one', async () => {
        const answers: ((result: PlaceSearchResult) => void)[] = [];
        const search = vi.fn((_text: string) => new Promise<PlaceSearchResult>((resolve) => answers.push(resolve)));
        const { user, field } = setup(search);

        await user.type(field, 'Lo');
        await waitFor(() => expect(answers).toHaveLength(1));
        await user.type(field, 'ndon, C');
        await waitFor(() => expect(answers).toHaveLength(2));

        answers[1]!(found(ontario));
        await screen.findByRole('option', { name: ontario.label });
        answers[0]!(found(london));
        await new Promise((resolve) => setTimeout(resolve, 20));

        expect(screen.getAllByRole('option').map((option) => option.textContent)).toEqual([ontario.label]);
    });

    it('says when nothing is found, and when the search fails', async () => {
        const search = vi.fn(async (_text: string) => found());
        const { user, field } = setup(search);

        await user.type(field, 'Atlantis');
        expect(await screen.findByText(/No town starts with this/)).toBeVisible();

        search.mockRejectedValue(new Error('offline'));
        await user.type(field, '{Backspace}');
        expect(await screen.findByText(/not available/)).toBeVisible();
    });
});

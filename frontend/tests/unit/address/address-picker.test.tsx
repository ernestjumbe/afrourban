import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AddressPicker } from '@/components/address/AddressPicker';
import type { Address, AddressSearchResult } from '@/components/address/schemas';

afterEach(cleanup);

function address(label: string, extra: Partial<Address> = {}): Address {
    return {
        label,
        venue: null,
        street: label.split(',')[0]!,
        postcode: null,
        state: null,
        place: { id: 1, name: 'Accra', region: 'Greater Accra', country: 'Ghana' },
        place_is_nearest: false,
        latitude: 5.55,
        longitude: -0.2,
        ...extra,
    };
}

const ring = address('12 Ring Road, Accra, Ghana');
const oxford = address('3 Oxford Street, Accra, Ghana', { venue: 'Republic Bar' });
const malmo = address('Möllevången 4, Malmö, Sweden');
const found = (...results: Address[]): AddressSearchResult => ({ available: true, results });
const unavailable: AddressSearchResult = { available: false, results: [] };

function setup({ previous, search = vi.fn(async (_text: string) => found(ring, oxford)) }: { previous?: Address[]; search?: ReturnType<typeof vi.fn<(text: string) => Promise<AddressSearchResult>>> } = {}) {
    const onChoose = vi.fn();
    const submit = vi.fn((event: Event) => event.preventDefault());

    render(
        <form>
            <label htmlFor="find">Find the address</label>
            <AddressPicker id="find" previous={previous} search={search} onChoose={onChoose} />
            <button>Save</button>
        </form>,
    );
    document.querySelector('form')!.addEventListener('submit', submit);

    return { user: userEvent.setup(), search, onChoose, submit, field: screen.getByRole('combobox', { name: 'Find the address' }) };
}

const pause = () => new Promise((resolve) => setTimeout(resolve, 400));
const optionTexts = () => screen.getAllByRole('option').map((option) => option.textContent);

describe('AddressPicker', () => {
    it('asks once, from three characters and after a pause', async () => {
        const { user, field, search } = setup();

        await user.type(field, '12');
        await pause();
        expect(search).not.toHaveBeenCalled();

        await user.type(field, ' ri');
        const group = await screen.findByRole('group', { name: 'Suggestions' });
        expect(within(group).getAllByRole('option')).toHaveLength(2);
        expect(optionTexts()).toEqual([ring.label, `Republic Bar, ${oxford.label}`]);
        expect(search.mock.calls).toEqual([['12 ri']]);
        expect(screen.getByRole('status')).toHaveTextContent('2 addresses found.');
        expect(screen.queryByRole('group', { name: 'Used before' })).toBeNull();
    });

    it('is used with only the keyboard and never sends the form', async () => {
        const { user, field, onChoose, submit } = setup();

        // The two credits come before the field, so that Tab goes on to the fields below.
        await user.tab();
        await user.tab();
        await user.tab();
        expect(field).toHaveFocus();
        await user.keyboard('ring{Enter}');
        await screen.findAllByRole('option');
        await user.keyboard('{Enter}');
        expect(onChoose).not.toHaveBeenCalled();

        await user.keyboard('{ArrowDown}{ArrowDown}');
        expect(field).toHaveAttribute('aria-activedescendant', screen.getAllByRole('option')[1]!.id);
        await user.keyboard('{Enter}{Enter}');

        expect(onChoose.mock.calls).toEqual([[oxford]]);
        expect(field).toHaveValue(`Republic Bar, ${oxford.label}`);
        expect(screen.queryByRole('option')).toBeNull();
        expect(screen.getByRole('status')).toHaveTextContent('The address is filled in below.');
        await user.tab();
        expect(document.activeElement?.tagName).not.toBe('A');
        expect(screen.getByRole('status')).toHaveTextContent('The address is filled in below.');
        expect(screen.getByRole('status')).not.toHaveClass('sr-only');
        expect(submit).not.toHaveBeenCalled();
    });

    it('does not mark or take the only suggestion by itself, because it would replace the fields', async () => {
        const { user, field, onChoose } = setup({ search: vi.fn(async (_text: string) => found(ring)) });

        await user.type(field, 'ring');
        await screen.findByRole('option');
        await user.tab();

        expect(onChoose).not.toHaveBeenCalled();
    });

    it('does not send the typed text with the form', async () => {
        const { user, field } = setup();

        await user.type(field, 'my home');

        expect([...new FormData(document.querySelector('form')!).keys()]).toEqual([]);
    });

    it('drops an answer that arrives after a newer one', async () => {
        const answers: ((result: AddressSearchResult) => void)[] = [];
        const { user, field } = setup({ search: vi.fn((_text: string) => new Promise<AddressSearchResult>((resolve) => answers.push(resolve))) });

        await user.type(field, 'rin');
        await waitFor(() => expect(answers).toHaveLength(1));
        await user.type(field, 'g');
        await waitFor(() => expect(answers).toHaveLength(2));
        answers[1]!(found(ring));
        await screen.findByRole('option');
        answers[0]!(found(oxford));
        await new Promise((resolve) => setTimeout(resolve, 20));

        expect(optionTexts()).toEqual([ring.label]);
    });

    it('says that it is searching when the answer takes a moment', async () => {
        let answer: (result: AddressSearchResult) => void = () => {};
        const { user, field } = setup({ search: vi.fn((_text: string) => new Promise<AddressSearchResult>((resolve) => (answer = resolve))) });

        await user.type(field, 'ring');
        await pause();
        expect(screen.queryByText('Searching…')).toBeNull();
        expect(await screen.findByText('Searching…')).not.toHaveClass('sr-only');
        answer(found(ring));
        await screen.findByRole('option');
        expect(screen.queryByText('Searching…')).toBeNull();
    });

    it('stops saying that it is searching when someone leaves the field', async () => {
        const { user, field } = setup({ search: vi.fn((_text: string) => new Promise<AddressSearchResult>(() => {})) });

        await user.type(field, 'ring');
        await screen.findByText('Searching…');
        await user.tab();

        expect(screen.queryByText('Searching…')).toBeNull();
    });

    it('offers nothing on focus without addresses that were used before', async () => {
        const { user, field } = setup();

        await user.click(field);

        expect(field).toHaveAttribute('aria-expanded', 'false');
    });

    it('offers earlier addresses at once, filters them by every word and needs no request for them', async () => {
        const { user, field, search, onChoose } = setup({ previous: [ring, oxford, malmo] });

        await user.click(field);
        expect(within(screen.getByRole('group', { name: 'Used before' })).getAllByRole('option')).toHaveLength(3);

        await user.type(field, 'accra republic');
        expect(optionTexts()).toEqual([`Republic Bar, ${oxford.label}`]);
        await user.clear(field);
        await user.type(field, 'malmo');
        expect(optionTexts()).toEqual([malmo.label]);
        await user.click(screen.getByRole('option'));
        await pause();

        expect(onChoose.mock.calls).toEqual([[malmo]]);
        expect(search).not.toHaveBeenCalled();
    });

    it('keeps the marked earlier address when the suggestions arrive below it', async () => {
        const { user, field, onChoose } = setup({ previous: [ring], search: vi.fn(async (_text: string) => found(malmo)) });

        await user.type(field, 'ring');
        await user.keyboard('{ArrowDown}');
        await screen.findByRole('group', { name: 'Suggestions' });
        expect(optionTexts()).toEqual([ring.label, malmo.label]);
        expect(screen.getByRole('status')).toHaveTextContent('2 addresses found.');
        await user.keyboard('{Enter}');

        expect(onChoose).toHaveBeenCalledWith(ring);
    });

    it('says when search is not available, and still says so after leaving the field', async () => {
        const { user, field } = setup({ search: vi.fn(async (_text: string) => unavailable) });

        await user.type(field, 'ring');
        const message = await screen.findByText('Address search is not available right now. Enter the address below.');
        await user.tab();

        expect(message).toBeVisible();
        expect(message).not.toHaveClass('sr-only');
    });

    it('keeps earlier addresses when the search fails', async () => {
        const { user, field, onChoose } = setup({ previous: [ring], search: vi.fn(async (_text: string) => Promise.reject(new Error('offline'))) });

        await user.type(field, 'ring');
        expect(await screen.findByText(/not available right now/)).not.toHaveClass('sr-only');
        await user.click(screen.getByRole('option', { name: ring.label }));

        expect(onChoose).toHaveBeenCalledWith(ring);
        expect(screen.queryByText(/not available/)).toBeNull();
    });

    it('says when nothing is found', async () => {
        const { user, field } = setup({ search: vi.fn(async (_text: string) => found()) });

        await user.type(field, 'atlantis');

        expect(await screen.findByText('No address found. Try another spelling, or enter the address below.')).not.toHaveClass('sr-only');
    });

    it('asks for the town when none was near enough', async () => {
        const { user, field } = setup({ search: vi.fn(async (_text: string) => found({ ...ring, place: null })) });

        await user.type(field, 'ring');
        await user.click(await screen.findByRole('option'));

        expect(screen.getByRole('status')).toHaveTextContent('Choose the town or city yourself.');
        expect(screen.getByRole('status')).not.toHaveClass('sr-only');
    });

    it('credits Geoapify and OpenStreetMap', () => {
        setup();

        expect(screen.getByRole('link', { name: 'Powered by Geoapify' })).toHaveAttribute('href', 'https://www.geoapify.com/');
        expect(screen.getByRole('link', { name: '© OpenStreetMap' })).toHaveAttribute('href', 'https://www.openstreetmap.org/copyright');
    });
});

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { EventForm } from '@/app/account/hosting/_components/EventForm';
import { EVENT_FORM_FIELDS, eventFormValues, type EventFormState, type EventFormValues } from '@/app/account/hosting/_lib/schemas';
import type { Address } from '@/components/address/schemas';
import { formDataToStrings } from '@/lib/forms/form-state';

import { mareHall, onlineEvent, values } from './fixtures';

afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
});

const read = (data = new FormData(document.querySelector('form')!)) => formDataToStrings(data, EVENT_FORM_FIELDS) as EventFormValues;

type Options = {
    mode?: 'create' | 'edit';
    initialValues?: EventFormValues;
    previous?: Address[];
    businesses?: { id: number; name: string }[];
    hostName?: string;
    fieldErrors?: Record<string, string[]>;
    status?: 'success' | 'error';
};

function open({ mode = 'create', initialValues = eventFormValues(), previous = [], fieldErrors, status = 'error', ...props }: Options = {}) {
    const action = vi.fn(
        async (_prev: EventFormState, data: FormData): Promise<EventFormState> => ({ status, message: status === 'error' ? 'No.' : 'Event saved.', fieldErrors, values: read(data) }),
    );
    const searchAddresses = vi.fn(async () => ({ available: false, results: [] }));

    render(
        <EventForm
            mode={mode}
            action={action}
            previousAddresses={previous}
            searchPlaces={vi.fn(async () => ({ ok: true as const, places: [{ id: 4, label: 'Leeds, England, United Kingdom' }] }))}
            searchAddresses={searchAddresses}
            timeZones={['UTC', 'Africa/Lagos', 'Europe/London']}
            initialValues={initialValues}
            {...props}
        />,
    );

    return { user: userEvent.setup(), action, searchAddresses };
}

function browserZone(timeZone: string) {
    const real = Intl.DateTimeFormat.prototype.resolvedOptions;

    vi.spyOn(Intl.DateTimeFormat.prototype, 'resolvedOptions').mockImplementation(function (this: Intl.DateTimeFormat) {
        return { ...real.call(this), timeZone };
    });
}

describe('EventForm', () => {
    it('fills in an address from before, without a search, and sends it', async () => {
        const { user, action, searchAddresses } = open({ previous: [mareHall] });

        await user.click(screen.getByLabelText('Find the address'));
        await user.click(within(screen.getByRole('group', { name: 'Used before' })).getByRole('option', { name: /Mare Hall/ }));
        await user.type(screen.getByLabelText('Title'), 'Afrobeats Night');
        await user.click(screen.getByRole('button', { name: 'Create event' }));
        await screen.findByText('No.');

        const address = {
            venue: 'Mare Hall',
            address_street: '12 Mare Street',
            address_postcode: 'E8 3RH',
            place_id: '1',
            latitude: '51.5361',
            longitude: '-0.0573',
        };
        expect(read(action.mock.calls[0]![1])).toMatchObject({ ...address, title: 'Afrobeats Night', location_type: 'physical' });
        // And it is all still there after the error.
        expect(read()).toMatchObject({ ...address, title: 'Afrobeats Night' });
        expect(searchAddresses).not.toHaveBeenCalled();
    });

    it('takes an address by hand when search is not available', async () => {
        const { user } = open();

        await user.type(screen.getByLabelText('Find the address'), 'mare');
        expect(await screen.findByText(/Address search is not available right now/)).toBeVisible();
        await user.type(screen.getByLabelText('Venue (optional)'), 'The Shed');
        await user.type(screen.getByLabelText('Street and number (optional)'), '1 High Street');
        await user.type(screen.getByLabelText('Town or city'), 'Leeds');
        await user.click(await screen.findByRole('option', { name: /Leeds/ }));

        expect(read()).toMatchObject({ venue: 'The Shed', address_street: '1 High Street', place_id: '4', latitude: '', longitude: '' });
    });

    it('keeps the coordinates when only the name of the venue changes', async () => {
        const { user } = open({ mode: 'edit', initialValues: values() });

        await user.type(screen.getByLabelText('Venue (optional)'), ' Hall');
        expect(read()).toMatchObject({ venue: 'Freedom Park Hall', latitude: '6.449' });

        await user.type(screen.getByLabelText('Street and number (optional)'), 'a');
        expect(read()).toMatchObject({ latitude: '', longitude: '' });
    });

    it('keeps a typed venue when the chosen address has none, but not that of another address', async () => {
        const street = { ...mareHall, label: '3 Low Road, London', venue: null, street: '3 Low Road' };
        const { user } = open({ previous: [mareHall, street] });
        const choose = async (name: RegExp) => {
            await user.clear(screen.getByLabelText('Find the address'));
            await user.click(screen.getByLabelText('Find the address'));
            await user.click(await screen.findByRole('option', { name }));
        };

        await user.type(screen.getByLabelText('Venue (optional)'), 'My garden');
        await choose(/Low Road/);
        expect(read()).toMatchObject({ venue: 'My garden', address_street: '3 Low Road' });
        await choose(/Mare Hall/);
        expect(read().venue).toBe('Mare Hall');
        await choose(/Low Road/);
        expect(read().venue).toBe('');
    });

    it('names the town whose clock the times go by', async () => {
        const { user } = open();
        const town = screen.getByRole('combobox', { name: 'Town or city' });

        expect(screen.getAllByText('The time at the venue.')).toHaveLength(2);

        await user.type(town, 'lee');
        await user.click(await screen.findByRole('option', { name: /Leeds/ }));
        expect(screen.getAllByText('Local time in Leeds.')).toHaveLength(2);

        await user.type(town, 'x');
        expect(screen.getAllByText('The time at the venue.')).toHaveLength(2);
    });

    it('has its fields in three groups', () => {
        open();

        const group = (name: string) => within(screen.getByRole('group', { name }));

        expect(group('What is it?').getByLabelText('Title')).toBeInTheDocument();
        expect(group('Where is it?').getByRole('radiogroup', { name: 'Where is it?' })).toBeInTheDocument();
        expect(group('Where is it?').getByLabelText('Town or city')).toBeInTheDocument();
        expect(group('When is it?').getByLabelText('Starts')).toBeInTheDocument();
    });

    it('switches between a place and online, and loses nothing', async () => {
        browserZone('Africa/Lagos');
        const { user } = open({ initialValues: values({ timezone: '' }) });
        const street = screen.getByLabelText('Street and number (optional)');

        expect(street).toBeVisible();
        expect(screen.getByLabelText('Link to join')).not.toBeVisible();
        expect(screen.getAllByText('Local time in Lagos.')).toHaveLength(2);

        await user.click(screen.getByRole('radio', { name: 'Online' }));
        expect(street).not.toBeVisible();
        expect(screen.getByLabelText('Link to join')).toBeVisible();
        expect(screen.getByLabelText('Time zone')).toHaveValue('Africa/Lagos');
        expect(screen.getAllByText('In Lagos time.')).toHaveLength(2);

        await user.selectOptions(screen.getByLabelText('Time zone'), 'Europe/London');
        expect(screen.getAllByText('In London time.')).toHaveLength(2);

        await user.click(screen.getByRole('radio', { name: 'At a place' }));
        expect(street).toHaveValue('1 Hospital Road');
        expect(read().timezone).toBe('Europe/London');
    });

    it('offers a time zone that the server does not list', () => {
        browserZone('Asia/Calcutta');
        open();

        expect(read().timezone).toBe('Asia/Calcutta');
    });

    it.each(['Etc/Unknown', 'UTC'])('uses UTC when the browser says %s', (zone) => {
        browserZone(zone);
        open();

        expect(read().timezone).toBe('UTC');
    });

    it('keeps the time zone of a saved event, whatever the browser says', () => {
        browserZone('Africa/Lagos');
        open({ mode: 'edit', initialValues: eventFormValues(onlineEvent) });

        expect(screen.getByRole('radio', { name: 'Online' })).toBeChecked();
        expect(read()).toMatchObject({ timezone: 'Europe/London', start_local: '2027-07-10T18:00', web_url: 'https://example.com/live' });
    });

    it('asks who hosts only when there is a business', () => {
        open();
        expect(screen.queryByLabelText('Host')).toBeNull();
        cleanup();

        open({ businesses: [{ id: 5, name: 'Mama Put' }] });
        expect(within(screen.getByLabelText('Host')).getAllByRole('option').map((option) => option.textContent)).toEqual(['Yourself', 'Mama Put']);
        cleanup();

        open({ mode: 'edit', hostName: 'Mama Put', initialValues: values() });
        expect(screen.queryByLabelText('Host')).toBeNull();
        expect(screen.getByText('Mama Put')).toBeVisible();
    });

    it('goes to the first field with an error', async () => {
        const { user } = open({ fieldErrors: { title: ['Enter a title.'], end_local: ['End error.'] } });

        await user.click(screen.getByRole('button', { name: 'Create event' }));

        await screen.findByText('Enter a title.');
        expect(screen.getByLabelText('Title')).toHaveFocus();
    });

    it.each(['success', 'error'] as const)('stays at the button, with the message just above it, after a %s without a wrong field', async (status) => {
        const { user } = open({ mode: 'edit', initialValues: values(), status });
        const button = screen.getByRole('button', { name: 'Save changes' });

        await user.click(button);

        await screen.findByText(status === 'error' ? 'No.' : 'Event saved.');
        expect(button).toHaveFocus();
        expect(button.parentElement?.previousElementSibling).toHaveTextContent(status === 'error' ? 'No.' : 'Event saved.');
    });

    it('shows each error under its field, with every value kept', async () => {
        const errors = {
            host: ['Host error.'],
            title: ['Title error.'],
            description: ['Description error.'],
            category: ['Category error.'],
            web_url: ['Link error.'],
            timezone: ['Zone error.'],
            start_local: ['This time does not exist on that day.'],
            end_local: ['End error.'],
            tickets_url: ['Tickets error.'],
        };
        const { user } = open({ businesses: [{ id: 5, name: 'Mama Put' }], fieldErrors: errors });

        await user.selectOptions(screen.getByLabelText('Host'), '5');
        await user.type(screen.getByLabelText('Title'), 'Quiz');
        await user.type(screen.getByLabelText('Description'), 'Fun.');
        await user.selectOptions(screen.getByLabelText('Kind of event'), 'community');
        await user.click(screen.getByRole('radio', { name: 'Online' }));
        await user.type(screen.getByLabelText('Link to join'), 'example.com');
        await user.selectOptions(screen.getByLabelText('Time zone'), 'Africa/Lagos');
        fireEvent.change(screen.getByLabelText('Starts'), { target: { value: '2027-03-28T01:30' } });
        fireEvent.change(screen.getByLabelText('Ends'), { target: { value: '2027-03-28T04:00' } });
        await user.type(screen.getByLabelText('Link to tickets (optional)'), 'example.com/tickets');
        const before = read();
        await user.click(screen.getByRole('button', { name: 'Create event' }));
        await screen.findByText('No.');

        expect(read()).toEqual(before);
        expect(before).toMatchObject({ host: '5', category: 'community', location_type: 'web', timezone: 'Africa/Lagos', start_local: '2027-03-28T01:30' });
        const labels: Record<string, string> = {
            host: 'Host',
            title: 'Title',
            description: 'Description',
            category: 'Kind of event',
            web_url: 'Link to join',
            timezone: 'Time zone',
            start_local: 'Starts',
            end_local: 'Ends',
            tickets_url: 'Link to tickets (optional)',
        };
        for (const [name, [message]] of Object.entries(errors)) {
            expect(screen.getByLabelText(labels[name]!)).toHaveAccessibleDescription(expect.stringContaining(message!));
        }
    });
});

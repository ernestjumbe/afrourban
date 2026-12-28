import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { OrganizationForm } from '@/app/account/brand-spaces/_components/OrganizationForm';
import { TownPrompt } from '@/app/account/brand-spaces/_components/TownPrompt';
import { organizationFormValues } from '@/app/account/brand-spaces/_lib/schemas';
import type { Address } from '@/components/address/schemas';

afterEach(cleanup);

describe('OrganizationForm', () => {
    it('hides the address field while online-only is ticked', () => {
        render(<OrganizationForm mode="create" action={vi.fn()} searchPlaces={vi.fn()} searchAddresses={vi.fn()} initialValues={organizationFormValues()} />);

        const address = screen.getByLabelText('Street and number');
        const onlineOnly = screen.getByRole('checkbox', { name: /online only/i });

        expect(address).toBeVisible();
        expect(screen.getByLabelText('Town or city')).toBeVisible();

        fireEvent.click(onlineOnly);
        expect(address).not.toBeVisible();
        expect(screen.getByLabelText('Town or city')).not.toBeVisible();

        fireEvent.click(onlineOnly);
        expect(address).toBeVisible();
    });

    it('has the field that the link for a missing town points to', () => {
        const organization = { id: 7, name: 'Kente Cuts' } as React.ComponentProps<typeof TownPrompt>['organization'];
        render(
            <>
                <TownPrompt organization={organization} />
                <OrganizationForm mode="edit" action={vi.fn()} searchPlaces={vi.fn()} searchAddresses={vi.fn()} initialValues={organizationFormValues()} />
            </>,
        );
        const [path, id] = screen.getByRole('link', { name: 'Choose town for Kente Cuts' }).getAttribute('href')!.split('#');

        expect(path).toBe('/account/brand-spaces/7/edit');
        expect(screen.getByLabelText('Town or city')).toHaveAttribute('id', id);
    });

    it('prefills edit mode and offers all organization types', () => {
        render(
            <OrganizationForm
                mode="edit"
                action={vi.fn()}
                searchPlaces={vi.fn()} searchAddresses={vi.fn()}
                initialValues={{
                    name: 'Kente Cuts',
                    description: 'Fades.',
                    organization_type: 'barber',
                    is_online_only: 'on',
                    place_id: '',
                    place_label: '',
                    address_street: '',
                    address_postcode: '',
                    latitude: '',
                    longitude: '',
                    website_url: 'https://example.com',
                    contact_email: '',
                    contact_phone: '',
                }}
            />,
        );

        expect(screen.getByLabelText('Name')).toHaveValue('Kente Cuts');
        expect(screen.getByLabelText('Type')).toHaveValue('barber');
        expect(screen.getByLabelText('Website (optional)')).toHaveValue('https://example.com');
        expect(screen.getByRole('checkbox', { name: /online only/i })).toBeChecked();
        expect(screen.getByLabelText('Street and number')).not.toBeVisible();
        expect(screen.getAllByRole('option')).toHaveLength(11);
        expect(screen.getByRole('button', { name: 'Save changes' })).toBeInTheDocument();
    });

    it('keeps the chosen type after a failed submission resets the form', async () => {
        const action = vi.fn(async (_prev: unknown, formData: FormData) => ({
            status: 'error' as const,
            message: 'Please check the highlighted fields.',
            fieldErrors: { address_street: ['Enter a street and number, or mark the organization as online only.'] },
            values: {
                name: String(formData.get('name') ?? ''),
                description: String(formData.get('description') ?? ''),
                organization_type: String(formData.get('organization_type') ?? ''),
                is_online_only: '',
                place_id: String(formData.get('place_id') ?? ''),
                place_label: String(formData.get('place_label') ?? ''),
                address_street: '',
                address_postcode: '',
                latitude: '',
                longitude: '',
                website_url: '',
                contact_email: '',
                contact_phone: '',
            },
        }));

        render(<OrganizationForm mode="create" action={action} searchPlaces={vi.fn()} searchAddresses={vi.fn()} initialValues={{ ...organizationFormValues(), place_id: '4', place_label: 'Leeds' }} />);

        fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Lagos Sound Collective' } });
        fireEvent.change(screen.getByLabelText('Type'), { target: { value: 'event_organizer' } });
        fireEvent.click(screen.getByRole('button', { name: 'Add Brand Space' }));

        await waitFor(() => expect(screen.getByText(/Enter a street and number/)).toBeInTheDocument());
        expect(screen.getByLabelText('Type')).toHaveValue('event_organizer');
        expect(screen.getByLabelText('Name')).toHaveValue('Lagos Sound Collective');
        expect(screen.getByLabelText('Town or city')).toHaveValue('Leeds');
        expect(new FormData(document.querySelector('form')!).get('place_id')).toBe('4');
    });

    describe('address', () => {
        const mare: Address = {
            label: '12 Mare Street, London, E8 3RH, United Kingdom',
            venue: null,
            street: '12 Mare Street',
            postcode: 'E8 3RH',
            state: 'England',
            place: { id: 1, name: 'London', region: 'England', country: 'United Kingdom' },
            place_is_nearest: false,
            latitude: 51.5361,
            longitude: -0.0573,
        };
        const names = ['address_street', 'address_postcode', 'place_id', 'latitude', 'longitude'];
        const sent = (data = new FormData(document.querySelector('form')!)) => names.map((name) => data.get(name));
        const nearest = 'We picked the nearest town in our list.';

        function open(results: Address[] | null, action = vi.fn()) {
            render(
                <OrganizationForm
                    mode="create"
                    action={action}
                    searchPlaces={vi.fn(async () => ({ ok: true as const, places: [{ id: 4, label: 'Leeds, England, United Kingdom' }] }))}
                    searchAddresses={vi.fn(async () => ({ available: results !== null, results: results ?? [] }))}
                    initialValues={organizationFormValues()}
                />,
            );

            return userEvent.setup();
        }

        async function choose(user: ReturnType<typeof userEvent.setup>) {
            await user.type(screen.getByLabelText('Find the address'), 'mare');
            await user.click(await screen.findByRole('option', { name: /Mare/ }));
        }

        it('fills in every field, and keeps them after an error from the server', async () => {
            const action = vi.fn(async (_prev: unknown, data: FormData) => ({
                status: 'error' as const,
                message: 'No.',
                values: { ...organizationFormValues(), ...Object.fromEntries([...data.entries()].map(([key, value]) => [key, String(value)])) },
            }));
            const user = open([mare], action);

            await choose(user);
            expect(screen.getByLabelText('Street and number')).toHaveValue('12 Mare Street');
            expect(screen.getByLabelText('Postcode (optional)')).toHaveValue('E8 3RH');
            expect(screen.getByLabelText('Town or city')).toHaveValue('London, England, United Kingdom');

            const values = ['12 Mare Street', 'E8 3RH', '1', '51.5361', '-0.0573'];
            await user.click(screen.getByRole('button', { name: 'Add Brand Space' }));
            expect(await screen.findByText('No.')).toBeInTheDocument();
            expect(sent(action.mock.calls[0]![1])).toEqual(values);
            expect(sent()).toEqual(values);
        });

        it.each(['Street and number', 'Postcode (optional)', 'Town or city'])('removes the coordinates when "%s" changes', async (label) => {
            const user = open([mare]);

            await choose(user);
            await user.type(screen.getByLabelText(label), 'x');

            expect(sent().slice(3)).toEqual(['', '']);
        });

        it('says that the town is the nearest one, until it is changed', async () => {
            const user = open([{ ...mare, place_is_nearest: true }]);

            await choose(user);
            expect(screen.getByText(nearest)).toBeVisible();
            await user.clear(screen.getByLabelText('Town or city'));
            await user.type(screen.getByLabelText('Town or city'), 'Leeds');
            await user.click(await screen.findByRole('option', { name: /Leeds/ }));

            expect(screen.queryByText(nearest)).toBeNull();
            expect(sent()).toEqual(['12 Mare Street', 'E8 3RH', '4', '', '']);
        });

        it('uses the name of a building without a street, and leaves an unknown town empty', async () => {
            const user = open([{ ...mare, label: 'Mare Hall', venue: 'Mare Hall', street: null, postcode: null, place: null }]);

            await choose(user);

            expect(sent()).toEqual(['Mare Hall', '', '', '51.5361', '-0.0573']);
            expect(screen.getByLabelText('Town or city')).toHaveValue('');
        });

        it('works by hand when search is not available', async () => {
            const user = open(null);

            await user.type(screen.getByLabelText('Find the address'), 'mare');
            expect(await screen.findByText(/Address search is not available right now/)).toBeVisible();
            await user.type(screen.getByLabelText('Street and number'), '1 High Street');
            await user.type(screen.getByLabelText('Town or city'), 'Leeds');
            await user.click(await screen.findByRole('option', { name: /Leeds/ }));

            expect(sent()).toEqual(['1 High Street', '', '4', '', '']);
        });
    });
});

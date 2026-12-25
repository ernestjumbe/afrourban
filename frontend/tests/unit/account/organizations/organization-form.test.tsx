import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { OrganizationForm } from '@/app/account/organizations/_components/OrganizationForm';
import { organizationFormValues } from '@/app/account/organizations/_lib/schemas';

afterEach(cleanup);

describe('OrganizationForm', () => {
    it('hides the address field while online-only is ticked', () => {
        render(<OrganizationForm mode="create" action={vi.fn()} searchPlaces={vi.fn()} initialValues={organizationFormValues()} />);

        const address = screen.getByLabelText('Address');
        const onlineOnly = screen.getByRole('checkbox', { name: /online only/i });

        expect(address).toBeVisible();
        expect(screen.getByLabelText('Town or city')).toBeVisible();

        fireEvent.click(onlineOnly);
        expect(address).not.toBeVisible();
        expect(screen.getByLabelText('Town or city')).not.toBeVisible();

        fireEvent.click(onlineOnly);
        expect(address).toBeVisible();
    });

    it('prefills edit mode and offers all organization types', () => {
        render(
            <OrganizationForm
                mode="edit"
                action={vi.fn()}
                searchPlaces={vi.fn()}
                initialValues={{
                    name: 'Kente Cuts',
                    description: 'Fades.',
                    organization_type: 'barber',
                    is_online_only: 'on',
                    place_id: '',
                    place_label: '',
                    physical_address: '',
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
        expect(screen.getByLabelText('Address')).not.toBeVisible();
        expect(screen.getAllByRole('option')).toHaveLength(11);
        expect(screen.getByRole('button', { name: 'Save changes' })).toBeInTheDocument();
    });

    it('keeps the chosen type after a failed submission resets the form', async () => {
        const action = vi.fn(async (_prev: unknown, formData: FormData) => ({
            status: 'error' as const,
            message: 'Please check the highlighted fields.',
            fieldErrors: { physical_address: ['Enter an address, or mark the organization as online only.'] },
            values: {
                name: String(formData.get('name') ?? ''),
                description: String(formData.get('description') ?? ''),
                organization_type: String(formData.get('organization_type') ?? ''),
                is_online_only: '',
                place_id: String(formData.get('place_id') ?? ''),
                place_label: String(formData.get('place_label') ?? ''),
                physical_address: '',
                website_url: '',
                contact_email: '',
                contact_phone: '',
            },
        }));

        render(<OrganizationForm mode="create" action={action} searchPlaces={vi.fn()} initialValues={{ ...organizationFormValues(), place_id: '4', place_label: 'Leeds' }} />);

        fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Lagos Sound Collective' } });
        fireEvent.change(screen.getByLabelText('Type'), { target: { value: 'event_organizer' } });
        fireEvent.click(screen.getByRole('button', { name: 'Create organization' }));

        await waitFor(() => expect(screen.getByText(/Enter an address/)).toBeInTheDocument());
        expect(screen.getByLabelText('Type')).toHaveValue('event_organizer');
        expect(screen.getByLabelText('Name')).toHaveValue('Lagos Sound Collective');
        expect(screen.getByLabelText('Town or city')).toHaveValue('Leeds');
        expect(new FormData(document.querySelector('form')!).get('place_id')).toBe('4');
    });
});

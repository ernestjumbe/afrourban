import { cleanup, render, screen, within } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';

vi.mock('@/auth', () => ({ auth: vi.fn(async () => ({ user: { id: '1' } })) }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn() }));

import OrganizationsPage from '@/app/account/organizations/page';
import { djangoGet } from '@/lib/api/django-client';

afterEach(cleanup);

it('asks for a town only where one is missing', async () => {
    const organization = {
        owner_id: 1,
        description: '',
        organization_type: 'bar',
        is_online_only: false,
        physical_address: '1 High Street',
        place: null,
        logo_url: null,
        cover_image_url: null,
    };
    const results = [
        { ...organization, id: 1, name: 'No town' },
        { ...organization, id: 2, name: 'Has town', place: { id: 4, name: 'Leeds', region: 'England', country: 'United Kingdom' } },
        { ...organization, id: 3, name: 'Online', is_online_only: true, physical_address: null },
    ];
    vi.mocked(djangoGet).mockResolvedValue({ ok: true, status: 200, data: { count: 3, next: null, previous: null, results } as never });

    render(await OrganizationsPage({ searchParams: Promise.resolve({}) }));

    const asking = screen.getAllByRole('listitem').filter((row) => within(row).queryByText(/Choose your town from the list/));

    expect(asking).toHaveLength(1);
    expect(within(asking[0]!).getByRole('link', { name: 'Choose town for No town' })).toBeInTheDocument();
});

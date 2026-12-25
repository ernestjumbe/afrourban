// @vitest-environment node
import { NextRequest } from 'next/server';
import { expect, it, vi } from 'vitest';

vi.mock('@/auth', () => ({ auth: vi.fn(), isAuthConfigured: () => false }));

import { proxy } from '@/proxy';

it('passes on the real path and query, whatever the browser says they are', async () => {
    const response = await proxy(
        new NextRequest('http://localhost/search?q=jollof', {
            headers: { 'x-afrourban-pathname': '/evil', 'x-afrourban-search': '?evil=1' },
        }),
    );

    expect(response?.headers.get('x-middleware-request-x-afrourban-pathname')).toBe('/search');
    expect(response?.headers.get('x-middleware-request-x-afrourban-search')).toBe('?q=jollof');
});

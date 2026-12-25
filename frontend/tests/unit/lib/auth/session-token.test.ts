// @vitest-environment node
import { afterEach, expect, it, vi } from 'vitest';

import { getDjangoAccessToken } from '@/lib/auth/session-token';
import { resetRuntimeConfigForTests } from '@/lib/env';

const mocks = vi.hoisted(() => ({ cookies: vi.fn() }));

vi.mock('next/headers', () => ({ cookies: mocks.cookies }));

afterEach(() => {
    vi.unstubAllEnvs();
    resetRuntimeConfigForTests();
});

it('reads the cookies even without a secret, so pages are not prerendered signed out', async () => {
    vi.stubEnv('AUTH_SECRET', undefined);
    vi.stubEnv('FRONTEND_PORT', '3030');
    vi.stubEnv('SITE_URL', 'http://localhost:3030');
    resetRuntimeConfigForTests();
    mocks.cookies.mockResolvedValue({ getAll: () => [], toString: () => '' });

    expect(await getDjangoAccessToken()).toBeNull();
    expect(mocks.cookies).toHaveBeenCalledOnce();
});

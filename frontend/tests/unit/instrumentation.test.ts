// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const init = vi.fn();
const captureRequestError = vi.fn();

vi.mock('@sentry/nextjs', () => ({ init, captureRequestError }));

describe('instrumentation', () => {
    beforeEach(() => {
        vi.resetModules();
        init.mockReset();
        captureRequestError.mockReset();
        vi.stubEnv('NEXT_RUNTIME', 'nodejs');
    });

    afterEach(() => {
        vi.unstubAllEnvs();
    });

    it('does not initialise Sentry without a DSN', async () => {
        vi.stubEnv('SENTRY_FRONTEND_DSN', '');
        const { register, onRequestError } = await import('@/instrumentation');

        await register();
        await onRequestError(new Error('boom'), { path: '/', method: 'GET', headers: {} }, {
            routerKind: 'App Router',
            routePath: '/',
            routeType: 'render',
            renderSource: 'react-server-components',
            revalidateReason: undefined,
        });

        expect(init).not.toHaveBeenCalled();
        expect(captureRequestError).not.toHaveBeenCalled();
    });

    it('initialises Sentry on the Node.js server with privacy settings when a DSN is set', async () => {
        vi.stubEnv('SENTRY_FRONTEND_DSN', 'https://public@example.ingest.sentry.io/1');
        vi.stubEnv('SENTRY_ENVIRONMENT', 'production');
        vi.stubEnv('RELEASE_ID', 'sha-abc123');
        const { register } = await import('@/instrumentation');

        await register();

        expect(init).toHaveBeenCalledWith(
            expect.objectContaining({
                dsn: 'https://public@example.ingest.sentry.io/1',
                environment: 'production',
                release: 'sha-abc123',
                dataCollection: { userInfo: false, cookies: false, httpBodies: [] },
            }),
        );
    });

    it('does nothing on the edge runtime even with a DSN', async () => {
        vi.stubEnv('NEXT_RUNTIME', 'edge');
        vi.stubEnv('SENTRY_FRONTEND_DSN', 'https://public@example.ingest.sentry.io/1');
        const { register } = await import('@/instrumentation');

        await register();

        expect(init).not.toHaveBeenCalled();
    });
});

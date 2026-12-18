import { defineConfig, devices } from '@playwright/test';

const port = process.env.FRONTEND_PORT ?? '3030';
const baseURL = process.env.PLAYWRIGHT_BASE_URL ?? `http://127.0.0.1:${port}`;
// Placeholder for the managed test server only; real environments set AUTH_SECRET themselves.
const authSecret = process.env.AUTH_SECRET ?? 'playwright-managed-server-placeholder';
const managedWebServer = process.env.PLAYWRIGHT_BASE_URL
    ? undefined
    : {
        command: `NODE_ENV=test FRONTEND_PORT=${port} SITE_URL=${baseURL} AUTH_SECRET=${authSecret} npm run dev -- --hostname 127.0.0.1 --port ${port}`,
        url: baseURL,
        reuseExistingServer: true,
    };

export default defineConfig({
    testDir: './tests/e2e',
    fullyParallel: true,
    retries: process.env.CI ? 2 : 0,
    use: {
        baseURL,
        trace: 'on-first-retry',
        // The local HTTPS gateway (https://localhost:3443) uses a self-signed certificate.
        ignoreHTTPSErrors: baseURL.startsWith('https://localhost'),
    },
    webServer: managedWebServer,
    projects: [
        {
            name: 'chromium',
            use: { ...devices['Desktop Chrome'] },
        },
    ],
});
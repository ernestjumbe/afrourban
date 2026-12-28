import { execSync } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { crc32, deflateSync } from 'node:zlib';

import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test';

/**
 * Helpers for browser tests that need a real Django backend.
 *
 * Set `E2E_DJANGO_MANAGE` to the command prefix that runs `manage.py` for the
 * backend the site under test talks to, for example:
 *
 *     E2E_DJANGO_MANAGE="docker exec -i afrourban-backend-1 python manage.py"
 *
 * Specs that use these helpers skip themselves when it is unset.
 */
export const djangoManage = process.env.E2E_DJANGO_MANAGE ?? '';

export const djangoSkipReason = 'Set E2E_DJANGO_MANAGE to run browser tests against a real Django backend.';

export type TestUser = { email: string; username: string; password: string };

/** Create a fresh, email-verified user through the DEBUG-only `create_test_user` command. An adult without a `dateOfBirth`. */
export function createTestUser(label: string, dateOfBirth?: string): TestUser {
    const id = `${Date.now().toString(36)}${randomBytes(2).toString('hex')}`;
    const user: TestUser = {
        email: `e2e.${label}.${id}@example.test`,
        username: `e2e_${label}_${id}`.slice(0, 30),
        password: `E2e-${randomBytes(12).toString('base64url')}-9a`,
    };

    const birth = dateOfBirth ? ` --date-of-birth ${dateOfBirth}` : '';

    execSync(`${djangoManage} create_test_user --email ${user.email} --username ${user.username}${birth}`, {
        input: `${user.password}\n`,
        stdio: ['pipe', 'pipe', 'pipe'],
    });

    return user;
}

/** Run Python in `manage.py shell`, for what no command does. Returns what it prints. */
export function djangoShell(code: string): string {
    return execSync(`${djangoManage} shell`, { input: code, stdio: ['pipe', 'pipe', 'pipe'], encoding: 'utf8' });
}

/**
 * Sign in through the real login form and wait to land on `path`. A fresh user
 * has not accepted the Terms, so when the backend has published Terms this also
 * accepts them on the way.
 */
export async function signIn(page: Page, user: Pick<TestUser, 'email' | 'password'>, path = '/account/profile') {
    await page.goto(`/login?callbackUrl=${encodeURIComponent(path)}`);
    await page.locator('#email').fill(user.email);
    await page.locator('#password').fill(user.password);
    await page.getByRole('button', { name: /^log in$/i }).click();
    await expect(page).not.toHaveURL(/\/login/);

    if (new URL(page.url()).pathname === '/legal/accept') {
        await page.getByRole('button', { name: 'I accept' }).click();
    }

    await expect(page).toHaveURL(new RegExp(`${path.replace(/[/?]/g, '\\$&')}$`));
    await waitForHydration(page);
}

/**
 * Wait until React has hydrated the page, so typed values are not lost to a
 * late hydration of controlled inputs. The signed-in navigation's Account link
 * only renders once the client session has loaded.
 */
export async function waitForHydration(page: Page) {
    await page.waitForLoadState('networkidle');
    await expect(page.getByRole('link', { name: 'Account', exact: true }).first()).toBeVisible();
}

/** A 1×1 PNG, small enough for any upload rule. */
export const tinyPng = {
    name: 'pixel.png',
    mimeType: 'image/png',
    buffer: Buffer.from(
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
        'base64',
    ),
};

/** A PNG of random colours. Random pixels do not compress, so 1500 × 1500 is about 6.5 MB. */
export function noisePng(width: number, height: number) {
    const chunk = (type: string, data: Buffer) => {
        const body = Buffer.concat([Buffer.from(type, 'latin1'), data]);
        const length = Buffer.alloc(4);
        const checksum = Buffer.alloc(4);
        length.writeUInt32BE(data.length);
        checksum.writeUInt32BE(crc32(body));

        return Buffer.concat([length, body, checksum]);
    };
    const header = Buffer.alloc(13);
    header.writeUInt32BE(width, 0);
    header.writeUInt32BE(height, 4);
    // 8 bits for each of red, green and blue.
    header.set([8, 2, 0, 0, 0], 8);
    const row = 1 + width * 3;
    const pixels = randomBytes(row * height);

    for (let y = 0; y < height; y += 1) {
        pixels[y * row] = 0;
    }

    return {
        name: 'photo.png',
        mimeType: 'image/png',
        buffer: Buffer.concat([
            Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
            chunk('IHDR', header),
            chunk('IDAT', deflateSync(pixels, { level: 1 })),
            chunk('IEND', Buffer.alloc(0)),
        ]),
    };
}

/** Record every request the page makes that leaves the site's own origin (blob: and data: URLs excluded). */
export function trackCrossOriginRequests(page: Page, siteOrigin: string): string[] {
    const crossOrigin: string[] = [];

    page.on('request', (request) => {
        const url = request.url();

        if (!url.startsWith('blob:') && !url.startsWith('data:') && new URL(url).origin !== siteOrigin) {
            crossOrigin.push(url);
        }
    });

    return crossOrigin;
}

/** A second, signed-out browser context with the project's baseURL and HTTPS settings. */
export function newProjectContext(browser: Browser): Promise<BrowserContext> {
    const { baseURL, ignoreHTTPSErrors } = test.info().project.use;

    return browser.newContext({ baseURL, ignoreHTTPSErrors });
}

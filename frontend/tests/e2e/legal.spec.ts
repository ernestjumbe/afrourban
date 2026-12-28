import { expect, test } from '@playwright/test';
import { encode } from 'next-auth/jwt';

// No Django backend runs in these tests: they cover routing, the footer, the
// registration consent rule and the re-accept gate. Recording an acceptance
// needs Django and is covered by backend API tests and unit tests.

// Must match the managed web server's AUTH_SECRET in playwright.config.ts.
const AUTH_SECRET = process.env.AUTH_SECRET ?? 'playwright-managed-server-placeholder';
const SESSION_COOKIE = 'authjs.session-token';

async function sessionCookie(termsNeedsAcceptance: boolean): Promise<string> {
    return encode({
        secret: AUTH_SECRET,
        salt: SESSION_COOKIE,
        token: {
            sub: '42',
            userId: '42',
            email: 'kwame@example.com',
            isStaff: false,
            accessToken: 'test-access',
            refreshToken: 'test-refresh',
            // Far in the future so the proxy never tries to refresh against Django.
            accessTokenExpires: Date.now() + 60 * 60 * 1000,
            termsNeedsAcceptance,
        },
    });
}

test.describe('Legal pages', () => {
    test('footer links to the three legal pages', async ({ page }) => {
        await page.goto('/');
        const legalNav = page.getByRole('navigation', { name: 'Legal' });

        await expect(legalNav.getByRole('link', { name: 'Terms of Service' })).toHaveAttribute('href', '/legal/terms');
        await expect(legalNav.getByRole('link', { name: 'Privacy Policy' })).toHaveAttribute('href', '/legal/privacy');
        await expect(legalNav.getByRole('link', { name: 'Cookie Policy' })).toHaveAttribute('href', '/legal/cookies');
    });

    test('unknown legal slugs are 404', async ({ page }) => {
        const response = await page.goto('/legal/refunds');

        expect(response?.status()).toBe(404);
    });
});

test.describe('Registration consent', () => {
    test('links the legal pages and blocks submit until the box is ticked', async ({ page }) => {
        await page.goto('/registration');

        const consent = page.getByRole('checkbox', { name: /terms of service/i });
        await expect(consent).not.toBeChecked();
        await expect(page.getByRole('main').getByRole('link', { name: 'Terms of Service' })).toHaveAttribute('href', '/legal/terms');
        await expect(page.getByRole('main').getByRole('link', { name: 'Privacy Policy' })).toHaveAttribute('href', '/legal/privacy');

        await page.locator('#username').fill('kwame_m');
        await page.locator('#email').fill('kwame@example.com');

        await expect(async () => {
            await page.getByRole('button', { name: /create account/i }).click();
            await expect(page.getByText('You must accept the Terms of Service')).toBeVisible({ timeout: 1000 });
        }).toPass();
        await expect(page).toHaveURL(/\/registration$/);
    });
});

test.describe('Terms re-accept gate', () => {
    test('sends a signed-in user who must re-accept to /legal/accept', async ({ page, context, baseURL }) => {
        await context.addCookies([{ name: SESSION_COOKIE, value: await sessionCookie(true), url: baseURL! }]);

        await page.goto('/quizzes?page=2');

        await expect(page).toHaveURL(/\/legal\/accept\?callbackUrl=%2Fquizzes%3Fpage%3D2$/);
        await expect(page.getByRole('heading', { level: 1, name: /terms of service have changed/i })).toBeVisible();

        // The gate must not catch the logo files.
        const logo = await page.request.get('/brand/lockup-white.svg', { maxRedirects: 0 });
        expect(logo.headers()['content-type']).toContain('image/svg+xml');
    });

    // Otherwise a read answered just after "I accept" puts the old session back and the gate asks again.
    test('reading a page leaves the session cookie as it was', async ({ page, context, baseURL }) => {
        const value = await sessionCookie(true);

        await context.addCookies([{ name: SESSION_COOKIE, value, url: baseURL! }]);
        const sessionLoaded = page.waitForResponse('**/api/auth/session');
        await page.goto('/quizzes');
        expect(await (await sessionLoaded).json()).toMatchObject({ termsNeedsAcceptance: true });

        const cookies = await context.cookies();
        expect(cookies.find((cookie) => cookie.name === SESSION_COOKIE)?.value).toBe(value);
    });

    test('leaves users who already accepted alone', async ({ page, context, baseURL }) => {
        await context.addCookies([{ name: SESSION_COOKIE, value: await sessionCookie(false), url: baseURL! }]);

        await page.goto('/legal/accept?callbackUrl=%2Fregistration');

        await expect(page).toHaveURL(/\/registration$/);
    });

    test('does not gate the legal pages themselves', async ({ page, context, baseURL }) => {
        await context.addCookies([{ name: SESSION_COOKIE, value: await sessionCookie(true), url: baseURL! }]);

        const response = await page.goto('/legal/privacy');

        // Not redirected; 404 here only because no Django backend serves content.
        expect(page.url()).toMatch(/\/legal\/privacy$/);
        expect(response?.status()).toBe(404);
    });
});

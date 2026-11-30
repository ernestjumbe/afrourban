import { expect, test } from '@playwright/test';

// These tests need no Django backend: they cover rendering, client-side
// validation, and the routing around the login page.
test.describe('Login page', () => {
    test('renders the auth page recipe with password login by default', async ({ page }) => {
        const pageErrors: string[] = [];

        page.on('pageerror', (error) => pageErrors.push(error.message));
        await page.goto('/login');

        await expect(page).toHaveTitle(/Log in \| AfroUrban/);
        await expect(page.getByRole('heading', { level: 1, name: 'Log in.' })).toBeVisible();
        await expect(page.getByTestId('page-shell-trim')).toBeVisible();
        await expect(page.getByRole('tab', { name: 'Password' })).toHaveAttribute('aria-selected', 'true');
        await expect(page.locator('#email')).toBeVisible();
        await expect(page.locator('#password')).toHaveAttribute('autocomplete', 'current-password');
        await expect(page.getByRole('main').getByRole('link', { name: 'Create an account' })).toHaveAttribute('href', '/registration');
        expect(pageErrors).toEqual([]);
    });

    test('validates on the client before contacting the server', async ({ page }) => {
        await page.goto('/login');
        await page.locator('#email').fill('not-an-email');

        // Retry the click: the first one can land before the form hydrates.
        await expect(async () => {
            await page.getByRole('button', { name: 'Log in', exact: true }).click();
            await expect(page.getByText('Please enter a valid email address')).toBeVisible({ timeout: 1000 });
        }).toPass();
        await expect(page.getByText('Enter your password')).toBeVisible();
        await expect(page).toHaveURL(/\/login$/);
    });

    test('switches to passkey login', async ({ page }) => {
        await page.goto('/login');

        await expect(async () => {
            await page.getByRole('tab', { name: 'Passkey' }).click();
            await expect(page.getByRole('button', { name: 'Log in with a passkey' })).toBeVisible({ timeout: 1000 });
        }).toPass();
        await expect(page.locator('#email')).toHaveCount(0);
    });

    test('is reachable from the navigation and the registration page', async ({ page }) => {
        await page.goto('/');
        await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'Login' }).click();
        await expect(page).toHaveURL(/\/login$/);

        await page.goto('/registration');
        await page.getByRole('main').getByRole('link', { name: 'Log in' }).click();
        await expect(page).toHaveURL(/\/login$/);
    });

    test('sends signed-out visitors from account routes to login with a return path', async ({ page }) => {
        await page.goto('/settings/profile?tab=security');

        await expect(page).toHaveURL(/\/login\?callbackUrl=%2Fsettings%2Fprofile%3Ftab%3Dsecurity$/);
        await expect(page.getByRole('heading', { level: 1, name: 'Log in.' })).toBeVisible();
    });

    test('fits a mobile viewport with a single search control', async ({ page }) => {
        await page.setViewportSize({ width: 390, height: 844 });
        await page.goto('/login');

        await expect(page.getByRole('button', { name: 'Open search' }).filter({ visible: true })).toHaveCount(1);
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    });
});

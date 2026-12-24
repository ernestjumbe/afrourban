import { expect, test } from '@playwright/test';

// These tests need no Django backend: they cover rendering, checks made by the
// Next.js server, and how the pages are reached.
test.describe('Password reset', () => {
    test('opens from the login page', async ({ page }) => {
        await page.goto('/login');
        await page.getByRole('link', { name: 'Forgot your password?' }).click();

        await expect(page).toHaveURL(/\/password-reset$/);
        await expect(page).toHaveTitle(/Reset your password \| AfroUrban/);
        await expect(page.getByRole('heading', { level: 1, name: 'Forgot your password?' })).toBeVisible();
    });

    test('refuses an invalid address', async ({ page }) => {
        await page.goto('/password-reset');
        await page.getByLabel('Email').fill('not-an-email');
        await page.getByRole('button', { name: 'Send reset link' }).click();

        await expect(page.getByText('Enter a valid email address.')).toBeVisible();
        await expect(page.getByLabel('Email')).toHaveValue('not-an-email');
    });

    test('offers a new link when the token is missing', async ({ page }) => {
        await page.goto('/password-reset/confirm');

        await expect(page.getByText('This link no longer works.')).toBeVisible();
        await page.getByRole('link', { name: 'Get a new link' }).click();
        await expect(page).toHaveURL(/\/password-reset$/);
    });

    test('shows the new password form for a link with a token', async ({ page }) => {
        await page.goto('/password-reset/confirm?token=MQ%3Aabc-def');

        await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', /noindex/);
        await expect(page.locator('meta[name="referrer"]')).toHaveAttribute('content', 'no-referrer');
        await page.getByLabel('New password', { exact: true }).fill('Fresh-Loom-1');
        await page.getByLabel('Confirm new password').fill('Different-1');
        await page.getByRole('button', { name: 'Set new password' }).click();

        await expect(page.getByText('Passwords do not match.')).toBeVisible();
    });
});

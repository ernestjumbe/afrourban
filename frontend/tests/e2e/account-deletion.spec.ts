import { expect, test } from '@playwright/test';

// These tests need no Django backend. Signed-in flows (blockers, organization
// deletion, account deletion) call Django from the Next.js server, which
// Playwright cannot intercept; unit tests and the manual check cover them.
test.describe('Account deletion', () => {
    test('sends signed-out visitors from account settings to login', async ({ page }) => {
        await page.goto('/settings/account');

        await expect(page).toHaveURL(/\/login\?callbackUrl=%2Fsettings%2Faccount$/);
    });

    test('shows the invalid-link state when the cancel link has no token', async ({ page }) => {
        await page.goto('/account-deletion/cancel');

        await expect(page.getByRole('heading', { level: 1, name: 'Changed your mind?' })).toBeVisible();
        await expect(page.getByText(/This link is invalid or has expired/)).toBeVisible();
        await expect(page.getByRole('button', { name: 'Keep my account' })).toHaveCount(0);
        await expect(page.getByRole('main').getByRole('link', { name: 'Log in' })).toHaveAttribute('href', '/login');
    });

    test('lets a signed-out visitor open the cancel link without logging in', async ({ page }) => {
        const pageErrors: string[] = [];

        page.on('pageerror', (error) => pageErrors.push(error.message));
        await page.goto('/account-deletion/cancel?token=sample-token');

        await expect(page).toHaveURL(/\/account-deletion\/cancel\?token=sample-token$/);
        await expect(page.getByRole('button', { name: 'Keep my account' })).toBeEnabled();
        expect(pageErrors).toEqual([]);
    });

    test('shows a dismissible deletion notice on the homepage', async ({ page }) => {
        await page.goto('/?notice=account-deletion-scheduled');

        const notice = page.getByRole('status').filter({ hasText: 'scheduled for deletion' });

        await expect(notice).toBeVisible();
        // Retry the click: the first one can land before the notice hydrates.
        await expect(async () => {
            await page.getByRole('button', { name: 'Dismiss notice' }).click();
            await expect(notice).toHaveCount(0, { timeout: 1000 });
        }).toPass();
        await expect(page).toHaveURL(/\/$/);
    });
});

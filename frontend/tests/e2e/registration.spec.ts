import { expect, test } from '@playwright/test';

import { listingsEnabled } from './support/features';

// ---------------------------------------------------------------------------
// T041: Registration page rendering and basic interaction
// ---------------------------------------------------------------------------
test.describe('Registration page', () => {
    test('has the site header and footer around it', async ({ page }) => {
        await page.goto('/registration');

        const primaryNav = page.getByRole('navigation', { name: 'Primary' });

        for (const label of ['Quizzes', ...(listingsEnabled ? ['Events', 'Brand Spaces'] : []), 'Log in']) {
            await expect(primaryNav.getByRole('link', { name: label })).toBeVisible();
        }

        await expect(page.getByRole('button', { name: /search/i })).toBeVisible();
        await expect(page.getByRole('button', { name: /switch to light theme/i })).toBeVisible();
        await expect(page.getByRole('contentinfo')).toBeVisible();
    });

    test('renders the registration page with form elements', async ({
        page,
    }) => {
        await page.goto('/registration');

        // Page heading
        await expect(
            page.getByRole('heading', {
                level: 1,
                name: /create your account/i,
            }),
        ).toBeVisible();

        // Auth method tabs
        await expect(
            page.getByRole('tab', { name: 'Passkey' }),
        ).toBeVisible();
        await expect(
            page.getByRole('tab', { name: 'Password' }),
        ).toBeVisible();

        // Form panel heading (design reference match)
        await expect(
            page.getByRole('heading', {
                level: 2,
                name: /pick how you want to sign in/i,
            }),
        ).toBeVisible();
        await expect(page.locator('#username')).toBeVisible();
        await expect(page.locator('#email')).toBeVisible();
        await expect(page.getByLabel('Date of birth')).toHaveAttribute('type', 'date');
        await expect(page.getByText('We never show your date of birth to others.')).toBeVisible();

        // Terms checkbox
        await expect(
            page.getByRole('checkbox', {
                name: /terms of service/i,
            }),
        ).toBeVisible();

        // Submit button
        await expect(
            page.getByRole('button', { name: /create account/i }),
        ).toBeVisible();

        // Login link
        await expect(
            page.getByRole('main').getByRole('link', { name: /log in/i }),
        ).toBeVisible();
    });

    test('passkey tab is active by default', async ({ page }) => {
        await page.goto('/registration');

        const passkeyTab = page.getByRole('tab', { name: 'Passkey' });
        await expect(passkeyTab).toHaveAttribute('aria-selected', 'true');

        await expect(
            page.getByText(/fingerprint|face|passkey/i).first(),
        ).toBeVisible();
    });

    test('refuses someone under 13 and keeps the form out of the address', async ({ page }) => {
        await page.goto('/registration');
        await page.getByLabel('Date of birth').fill(`${new Date().getFullYear() - 12}-01-01`);
        await page.getByRole('button', { name: /create account/i }).click();

        await expect(page.getByText('You must be at least 13 to have an account.')).toBeVisible();
        await expect(page.getByText(/You must be at least 13\. We never/)).toHaveCount(0);
        await expect(page).toHaveURL(/\/registration$/);
    });

    test('shows client-side validation on empty submit', async ({
        page,
    }) => {
        await page.goto('/registration');

        await page
            .getByRole('button', { name: /create account/i })
            .click();

        // The form should show validation feedback (terms unchecked is
        // caught by Zod before the form reaches the server)
        // Verify the page is still on the registration form (not navigated away)
        await expect(
            page.getByRole('heading', {
                level: 1,
                name: /create your account/i,
            }),
        ).toBeVisible();
    });
});

// ---------------------------------------------------------------------------
// T042: Email verification page — basic rendering
// ---------------------------------------------------------------------------
test.describe('Email verification page', () => {
    test('page loads without JavaScript errors', async ({ page }) => {
        const errors: string[] = [];
        page.on('pageerror', (err) => errors.push(err.message));

        await page.goto('/registration/email-verification');
        await page.waitForTimeout(3000);

        // The page should load without JS errors regardless of state
        expect(errors).toHaveLength(0);
    });
});

// ---------------------------------------------------------------------------
// T043: JavaScript error-free page loads
// ---------------------------------------------------------------------------
test.describe('No JavaScript errors', () => {
    test('registration page loads without errors', async ({ page }) => {
        const errors: string[] = [];
        page.on('pageerror', (err) => errors.push(err.message));

        await page.goto('/registration');
        await page.waitForTimeout(2000);

        expect(errors).toHaveLength(0);
    });
});

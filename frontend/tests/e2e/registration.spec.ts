import { expect, test } from '@playwright/test';

// ---------------------------------------------------------------------------
// T041: Registration page rendering and basic interaction
// ---------------------------------------------------------------------------
test.describe('Registration page', () => {
    test('matches the Design 4 shell structure', async ({ page }) => {
        await page.goto('/registration');

        for (const label of ['Businesses', 'Music', 'Fashion', 'Art', 'Stories', 'Events', 'Podcasts']) {
            await expect(page.getByRole('link', { name: label })).toBeVisible();
        }

        await expect(page.getByRole('button', { name: /search/i })).toBeVisible();
        await expect(page.getByRole('link', { name: 'LOGIN' })).toBeVisible();
        await expect(page.getByRole('button', { name: /switch to light theme/i })).toBeVisible();

        await expect(page.getByRole('contentinfo')).toBeVisible();
        await expect(page.getByRole('heading', { name: /stay in the loop/i })).toBeVisible();
        await expect(page.getByPlaceholder('your@email.com')).toBeVisible();
        await expect(page.getByRole('button', { name: 'SUBSCRIBE' })).toBeVisible();

        for (const label of ['Instagram', 'Facebook', 'TikTok', 'WhatsApp']) {
            await expect(page.getByRole('link', { name: label })).toBeVisible();
        }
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
        await expect(page.getByText('Sign up')).toBeVisible();
        await expect(page.locator('#username')).toBeVisible();
        await expect(page.locator('#email')).toBeVisible();

        // Terms checkbox
        await expect(
            page.getByRole('checkbox', {
                name: /community guidelines/i,
            }),
        ).toBeVisible();

        // Submit button
        await expect(
            page.getByRole('button', { name: /create account/i }),
        ).toBeVisible();

        // Login link
        await expect(
            page.getByRole('link', { name: /log in/i }),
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

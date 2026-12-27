import { expect, test } from '@playwright/test';

import { createTestUser, djangoManage, djangoSkipReason, signIn, tinyPng, trackCrossOriginRequests } from './support/django';

test.describe('account profile', () => {
    test('sends signed-out visitors to login with a return path', async ({ page }) => {
        await page.goto('/account/profile');

        await expect(page).toHaveURL(/\/login\?callbackUrl=%2Faccount%2Fprofile$/);
    });

    test.describe('with Django', () => {
        test.skip(!djangoManage, djangoSkipReason);

        test('edits the profile and avatar without the browser calling Django', async ({ page, baseURL }) => {
            const user = createTestUser('profile');
            const crossOrigin = trackCrossOriginRequests(page, new URL(baseURL ?? '').origin);

            await signIn(page, user, '/account/profile');

            // Set at registration, and only staff can change it afterwards.
            await expect(page.getByText('1 January 1990')).toBeVisible();
            await expect(page.locator('[name="date_of_birth"]')).toHaveCount(0);

            await page.getByLabel('Display name').fill('Ama Owusu');
            await page.getByLabel('Bio').fill('Curating Lagos sounds.');
            await expect(page.getByText('22/500')).toBeVisible();
            await page.getByRole('button', { name: 'Save profile' }).click();

            await expect(page.getByText('Profile saved.')).toBeVisible();
            await expect(page.getByRole('heading', { level: 2, name: 'Ama Owusu' })).toBeVisible();

            const avatar = page.locator('fieldset', { hasText: 'Avatar' });

            await avatar.locator('input[type="file"]').setInputFiles(tinyPng);
            await avatar.getByRole('button', { name: 'Upload' }).click();
            await expect(avatar.getByText(/avatar (updated|uploaded)/i)).toBeVisible();

            page.once('dialog', (dialog) => dialog.accept());
            await avatar.getByRole('button', { name: 'Remove' }).click();
            await expect(avatar.getByRole('button', { name: 'Remove' })).toHaveCount(0);

            await page.reload();
            await expect(page.getByLabel('Display name')).toHaveValue('Ama Owusu');
            expect(crossOrigin).toEqual([]);
        });
    });
});

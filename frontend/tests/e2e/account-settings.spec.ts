import { expect, test } from '@playwright/test';

import { createTestUser, djangoManage, djangoSkipReason, newProjectContext, signIn } from './support/django';

test.describe('account settings', () => {
    test.skip(!djangoManage, djangoSkipReason);

    test('changes the username once, then enforces the cooldown', async ({ page }) => {
        const user = createTestUser('name');
        const newUsername = `${user.username.slice(0, 26)}_new`;

        await signIn(page, user, '/account/settings');
        await expect(page.getByText(user.username, { exact: true })).toBeVisible();

        await page.getByLabel('New username').fill(newUsername);
        await page.getByRole('button', { name: 'Change username' }).click();
        await expect(page.getByText(`Username changed to ${newUsername}.`, { exact: false })).toBeVisible();
        await expect(page.getByText(newUsername, { exact: true })).toBeVisible();

        await page.reload();
        await expect(page.getByText(newUsername, { exact: true })).toBeVisible();

        await page.getByLabel('New username').fill(`${newUsername.slice(0, 26)}_two`);
        await page.getByRole('button', { name: 'Change username' }).click();
        await expect(page.getByText(/you can change your username again on/i)).toBeVisible();
    });

    test('changes the password and keeps the user signed in', async ({ page, browser }) => {
        const user = createTestUser('pass');
        const newPassword = `${user.password}-new`;

        await signIn(page, user, '/account/settings');

        await page.getByLabel('Current password').fill('not-the-password');
        await page.getByLabel('New password', { exact: true }).fill(newPassword);
        await page.getByLabel('Confirm new password').fill(newPassword);
        await page.getByRole('button', { name: 'Change password' }).click();
        await expect(page.getByText('Current password is incorrect.')).toBeVisible();

        await page.getByLabel('Current password').fill(user.password);
        await page.getByLabel('New password', { exact: true }).fill(newPassword);
        await page.getByLabel('Confirm new password').fill(newPassword);
        await page.getByRole('button', { name: 'Change password' }).click();
        await expect(page.getByText('Password changed.')).toBeVisible();

        await page.goto('/account/profile');
        await expect(page).toHaveURL(/\/account\/profile$/);

        const freshContext = await newProjectContext(browser);
        const freshPage = await freshContext.newPage();

        await signIn(freshPage, { email: user.email, password: newPassword }, '/account/profile');
        await freshContext.close();
    });
});

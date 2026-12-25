import { expect, test } from '@playwright/test';

import { createTestUser, djangoManage, djangoSkipReason, newProjectContext, signIn, tinyPng, waitForHydration } from './support/django';

test.describe('account organizations', () => {
    test.skip(!djangoManage, djangoSkipReason);

    test('creates, edits and brands an organization only its owner can open', async ({ page, browser }) => {
        const owner = createTestUser('orgown');

        await signIn(page, owner, '/account/organizations');
        await expect(page.getByText("You haven't added an organization yet.")).toBeVisible();

        await page.getByRole('link', { name: /new organization/i }).first().click();
        await page.getByLabel('Name').fill('Lagos Sound Collective');
        await page.getByLabel('Description').fill('Afrobeats nights and listening sessions.');
        await page.getByLabel('Type').selectOption('event_organizer');
        await page.getByRole('button', { name: 'Create organization' }).click();

        // A physical organization needs a town and an address; the typed values survive the error.
        await expect(page.getByText('Choose your town or city from the list.')).toBeVisible();
        await expect(page.getByText(/enter an address/i)).toBeVisible();
        await expect(page.getByLabel('Type')).toHaveValue('event_organizer');

        await page.getByRole('combobox', { name: 'Town or city' }).pressSequentially('lagos');
        await page.getByRole('option', { name: /^Lagos, .*Nigeria$/ }).click();
        await page.getByLabel('Address', { exact: true }).fill('12 Broad Street, Lagos');
        await page.getByRole('button', { name: 'Create organization' }).click();

        await expect(page).toHaveURL(/\/account\/organizations\/\d+\/edit\?created=1$/);
        await expect(page.getByRole('heading', { level: 2, name: 'Lagos Sound Collective' })).toBeVisible();
        const editPath = new URL(page.url()).pathname;
        await expect(page.getByRole('combobox', { name: 'Town or city' })).toHaveValue(/^Lagos, .*Nigeria$/);

        // The owner has a town, so nothing asks for one.
        await page.goto('/account/organizations');
        await expect(page.getByRole('heading', { name: 'Lagos Sound Collective' })).toBeVisible();
        await expect(page.getByText(/Choose your town from the list/)).toHaveCount(0);
        await page.goto(editPath);
        await waitForHydration(page);

        await page.getByRole('checkbox', { name: /online only/i }).check();
        await expect(page.getByLabel('Address', { exact: true })).toBeHidden();
        await page.getByRole('button', { name: 'Save changes' }).click();
        await expect(page.getByText(/saved|updated/i).first()).toBeVisible();

        const logo = page.locator('fieldset', { hasText: 'Logo' });

        await logo.locator('input[type="file"]').setInputFiles(tinyPng);
        await logo.getByRole('button', { name: 'Upload' }).click();
        await expect(logo.getByText('Logo updated.')).toBeVisible();

        await page.reload();
        const logoImage = page.locator('main img[src^="/media/"]').first();
        await expect(logoImage).toBeVisible();
        expect(await logoImage.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);

        const otherContext = await newProjectContext(browser);
        const otherPage = await otherContext.newPage();

        await signIn(otherPage, createTestUser('orgoth'), '/account/organizations');
        await expect(otherPage.getByText("You haven't added an organization yet.")).toBeVisible();

        const response = await otherPage.goto(editPath);
        expect(response?.status()).toBe(404);
        await otherContext.close();
    });
});

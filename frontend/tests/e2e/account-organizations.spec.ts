import { expect, test } from '@playwright/test';

import { createTestUser, djangoManage, djangoSkipReason, newProjectContext, signIn, tinyPng } from './support/django';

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

        // A physical organization needs an address; the typed values survive the error.
        await expect(page.getByText(/enter an address/i)).toBeVisible();
        await expect(page.getByLabel('Type')).toHaveValue('event_organizer');

        await page.getByLabel('Address', { exact: true }).fill('12 Broad Street, Lagos');
        await page.getByRole('button', { name: 'Create organization' }).click();

        await expect(page).toHaveURL(/\/account\/organizations\/\d+\/edit\?created=1$/);
        await expect(page.getByRole('heading', { level: 2, name: 'Lagos Sound Collective' })).toBeVisible();
        const editPath = new URL(page.url()).pathname;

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

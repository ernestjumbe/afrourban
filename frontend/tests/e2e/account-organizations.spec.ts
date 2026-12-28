import { expect, test } from '@playwright/test';

import { createTestUser, djangoManage, djangoSkipReason, newProjectContext, signIn, tinyPng, waitForHydration } from './support/django';
import { listingsEnabled, listingsSkipReason } from './support/features';

test.describe('account organizations', () => {
    test.skip(!djangoManage, djangoSkipReason);
    test.skip(!listingsEnabled, listingsSkipReason);

    test('creates, edits and brands an organization only its owner can open', async ({ page, browser }) => {
        const owner = createTestUser('orgown');

        await signIn(page, owner, '/account/brand-spaces');
        await expect(page.getByText("You haven't added a Brand Space yet.")).toBeVisible();

        await page.getByRole('link', { name: 'Add a Brand Space' }).first().click();
        await page.getByLabel('Name').fill('Lagos Sound Collective');
        await page.getByLabel('Description').fill('Afrobeats nights and listening sessions.');
        await page.getByLabel('Type').selectOption('event_organizer');
        await page.getByRole('button', { name: 'Add Brand Space' }).click();

        // A physical organization needs a town and an address; the typed values survive the error.
        await expect(page.getByText('Choose your town or city from the list.')).toBeVisible();
        await expect(page.getByText(/enter a street and number/i)).toBeVisible();
        await expect(page.getByLabel('Type')).toHaveValue('event_organizer');

        // Without a key for the address service, people are told and go on by hand.
        await page.getByRole('combobox', { name: 'Find the address' }).pressSequentially('12 Broad');
        await expect(page.getByText('Address search is not available right now. Enter the address below.')).toBeVisible();
        await page.getByRole('combobox', { name: 'Town or city' }).pressSequentially('lagos');
        await page.getByRole('option', { name: /^Lagos, .*Nigeria$/ }).click();
        await page.getByLabel('Street and number').fill('12 Broad Street');
        await page.getByRole('button', { name: 'Add Brand Space' }).click();

        await expect(page).toHaveURL(/\/account\/brand-spaces\/\d+\/edit\?created=1$/);
        await expect(page.getByRole('heading', { level: 2, name: 'Lagos Sound Collective' })).toBeVisible();
        const editPath = new URL(page.url()).pathname;
        await expect(page.getByLabel('Street and number')).toHaveValue('12 Broad Street');
        await expect(page.getByLabel('Postcode (optional)')).toHaveValue('');
        await expect(page.getByRole('combobox', { name: 'Town or city' })).toHaveValue(/^Lagos, .*Nigeria$/);

        // The owner has a town, so nothing asks for one.
        await page.goto('/account/brand-spaces');
        await expect(page.getByRole('heading', { name: 'Lagos Sound Collective' })).toBeVisible();
        await expect(page.getByText(/Choose your town from the list/)).toHaveCount(0);
        await page.goto(editPath);
        await waitForHydration(page);

        await page.getByRole('checkbox', { name: /online only/i }).check();
        await expect(page.getByLabel('Street and number')).toBeHidden();
        await page.getByRole('button', { name: 'Save changes' }).click();
        await expect(page.getByText(/saved|updated/i).first()).toBeVisible();

        const logo = page.locator('fieldset', { hasText: 'Logo' });

        await logo.locator('input[type="file"]').setInputFiles(tinyPng);
        await logo.getByRole('button', { name: 'Upload' }).click();
        await expect(logo.getByText('Logo updated.')).toBeVisible();

        const cover = page.locator('fieldset', { hasText: 'Cover image' });

        await cover.locator('input[type="file"]').setInputFiles(tinyPng);
        await cover.getByRole('button', { name: 'Upload' }).click();
        await expect(cover.getByText('Cover image updated.')).toBeVisible();
        page.once('dialog', (dialog) => dialog.accept());
        await cover.getByRole('button', { name: 'Remove' }).click();
        await expect(cover.getByRole('button', { name: 'Remove' })).toHaveCount(0);

        await page.reload();
        const logoImage = page.locator('main img[src^="/media/"]').first();
        await expect(logoImage).toBeVisible();
        expect(await logoImage.evaluate((image: HTMLImageElement) => image.decode().then(() => image.naturalWidth))).toBeGreaterThan(0);

        const otherContext = await newProjectContext(browser);
        const otherPage = await otherContext.newPage();

        await signIn(otherPage, createTestUser('orgoth'), '/account/brand-spaces');
        await expect(otherPage.getByText("You haven't added a Brand Space yet.")).toBeVisible();

        const response = await otherPage.goto(editPath);
        expect(response?.status()).toBe(404);
        await otherContext.close();
    });
});

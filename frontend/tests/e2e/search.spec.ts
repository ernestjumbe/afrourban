import { expect, test } from '@playwright/test';

import { createTestUser, djangoManage, djangoSkipReason, signIn, waitForHydration } from './support/django';
import { listingsEnabled, listingsSkipReason } from './support/features';

test.describe('search', () => {
    test.skip(!djangoManage, djangoSkipReason);
    test.skip(!listingsEnabled, listingsSkipReason);

    test('finds a new business by word, town and country, and narrows by type', async ({ page }) => {
        const user = createTestUser('search');
        const name = `Kente ${user.username.slice(-8)}`;

        await signIn(page, user, '/account/brand-spaces/new');
        await page.getByLabel('Name').fill(name);
        await page.getByLabel('Description').fill('Cloth, cut to size.');
        await page.getByLabel('Type').selectOption('retail_store');
        await page.getByRole('combobox', { name: 'Town or city' }).pressSequentially('accra, gh');
        await expect(page.getByRole('option', { name: /^Accra, .*Ghana$/ })).toBeVisible();
        await page.keyboard.press('Enter');
        await page.getByLabel('Street and number').fill('4 Oxford Street');
        await page.getByRole('button', { name: 'Add Brand Space' }).click();
        await expect(page).toHaveURL(/created=1$/);

        for (const place of ['Accra', 'ghana', 'Accra, GH']) {
            await page.goto(`/search?${new URLSearchParams({ q: name, place })}`);
            await expect(page.getByRole('main').getByRole('link', { name, exact: true })).toBeVisible();
            await expect(page.getByText('Quizzes and people have no place, so they are not shown.')).toBeVisible();
        }

        await waitForHydration(page);
        const types = page.getByRole('navigation', { name: 'Content type' });

        await types.getByRole('link', { name: /Brand Spaces/ }).click();
        await expect(page).toHaveURL(/type=brand-spaces$/);
        await expect(types.getByRole('link', { name: 'Brand Spaces 1' })).toHaveAttribute('aria-current', 'page');
        await expect(page.getByRole('heading', { level: 3, name })).toBeVisible();

        // Another place, and the type is kept.
        await page.getByLabel('Town, city or country').fill('Leeds');
        await page.getByRole('main').getByRole('button', { name: 'Search', exact: true }).click();
        await expect(page.getByRole('heading', { level: 1, name: / in Leeds$/ })).toBeVisible();
        await expect(page.getByText(/^Nothing found\./)).toBeVisible();
        await expect(page).toHaveURL(/type=brand-spaces/);

        await page.getByRole('link', { name: 'Clear search' }).click();
        await expect(page).toHaveURL(/\/search$/);
        await expect(page.getByLabel('Town, city or country')).toHaveValue('');
    });

    test('returns to the search after login, and explains dates and unknown places', async ({ page }) => {
        const user = createTestUser('searchin');

        await signIn(page, user, '/search?place=Leeds&date=30-days');
        await expect(page.getByText('Only events have a date, so Brand Spaces, quizzes and people are not shown.')).toBeVisible();
        await expect(page.getByRole('navigation', { name: 'Content type' })).toHaveCount(0);

        await page.getByLabel('When').selectOption('Choose dates');
        await page.getByLabel('From').fill('2099-01-10');
        await page.getByLabel('To', { exact: true }).fill('2099-01-09');
        await page.keyboard.press('Enter');
        await expect(page.getByText('The end date is before the start date.')).toBeVisible();

        // The dialog starts with the same search, and one Escape closes it.
        await page.goto('/search?q=jollof&place=Leeds');
        await waitForHydration(page);
        await page.getByRole('button', { name: 'Open search' }).click();
        await expect(page.getByRole('dialog').getByLabel('Words')).toHaveValue('jollof');
        await page.keyboard.press('Escape');
        await expect(page.getByRole('dialog')).toHaveCount(0);

        await page.goto('/search?place=Nosuchplace');
        await expect(page.getByText(/We do not know a place called “Nosuchplace”/)).toBeVisible();
    });
});

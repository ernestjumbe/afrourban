import { expect, test, type Page } from '@playwright/test';

import { createTestUser, djangoManage, djangoSkipReason, newProjectContext, signIn, noisePng, trackCrossOriginRequests, waitForHydration } from './support/django';
import { listingsEnabled, listingsSkipReason } from './support/features';

test('signed out, the hosting pages lead to the login and back', async ({ page }) => {
    test.skip(!listingsEnabled, listingsSkipReason);
    await page.goto('/account/hosting/new');
    await expect(page).toHaveURL(/\/login\?callbackUrl=%2Faccount%2Fhosting%2Fnew$/);
});

/** A day about two months from now, as `YYYY-MM-DD`. */
const day = new Date(Date.now() + 60 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);

const usedBefore = (page: Page) => page.getByRole('group', { name: 'Used before' }).getByRole('option');

/** The backend runs without a Geoapify key, so addresses are entered by hand. */
test.describe('hosting with Django', () => {
    test.skip(!djangoManage, djangoSkipReason);
    test.skip(!listingsEnabled, listingsSkipReason);
    test.describe.configure({ timeout: 120_000 });
    // Far from Lagos, so that a time of the browser would show.
    test.use({ timezoneId: 'America/Los_Angeles' });

    test('creates events, uses an address again, edits and brands one, and only for its host', async ({ page, browser, baseURL }) => {
        const host = createTestUser('host');
        const first = `Highlife ${host.username.slice(-8)}`;
        const second = `Juju ${host.username.slice(-8)}`;
        const elsewhere = trackCrossOriginRequests(page, new URL(baseURL!).origin);
        const main = page.getByRole('main');

        await signIn(page, host, '/account/hosting');
        await expect(page.getByText(/You have not created an event yet/)).toBeVisible();
        await main.getByRole('link', { name: 'Create event' }).click();
        await expect(page).toHaveURL(/\/hosting\/new$/);
        await waitForHydration(page);

        // Without a business there is nobody else to host for.
        await expect(page.getByLabel('Host')).toHaveCount(0);
        await page.getByRole('combobox', { name: 'Find the address' }).pressSequentially('1 Hosp');
        await expect(page.getByText('Address search is not available right now. Enter the address below.')).toBeVisible();

        await page.getByLabel('Title').fill(first);
        await page.getByLabel('Description').fill('Bring your dancing shoes.');
        await page.getByLabel('Kind of event').selectOption('music');
        await page.getByLabel('Venue (optional)').fill('Freedom Park');
        await page.getByLabel('Street and number (optional)').fill('1 Hospital Road');
        await page.getByRole('combobox', { name: 'Town or city' }).pressSequentially('lagos');
        await page.getByRole('option', { name: /^Lagos, .*Nigeria$/ }).click();
        await page.getByLabel('Starts').fill(`${day}T18:00`);
        await page.getByLabel('Ends').fill(`${day}T17:00`);
        await page.getByRole('button', { name: 'Create event' }).click();

        // The error stands under its field, and nothing is lost.
        await expect(page.getByLabel('Ends')).toHaveAccessibleDescription(/The end must be after the start\./);
        await expect(page.getByLabel('Kind of event')).toHaveValue('music');
        await expect(page.getByRole('combobox', { name: 'Town or city' })).toHaveValue(/^Lagos, .*Nigeria$/);
        await page.getByLabel('Ends').fill(`${day}T23:00`);
        await page.getByRole('button', { name: 'Create event' }).click();

        await expect(page).toHaveURL(/\/account\/hosting\/\d+\/edit\?created=1$/);
        await expect(page.getByText('Event created. You can add a cover image now.')).toBeVisible();
        const editPath = new URL(page.url()).pathname;
        const eventPath = `/events/${editPath.match(/\d+/)![0]}`;

        // 18:00 in Lagos is 18:00 for everyone, here for a browser in Los Angeles.
        await page.goto(eventPath);
        await expect(page.getByText(/, 18:00 to 23:00 local time$/).first()).toBeVisible();
        await expect(page.getByRole('link', { name: 'Edit event' })).toHaveAttribute('href', editPath);
        await page.goto(`/search?${new URLSearchParams({ q: first, date: 'custom', from: day, to: day })}`);
        await expect(main.getByRole('button', { name: new RegExp(`18:00\\s*${first}`) })).toBeVisible();

        // The second event takes the address of the first one, with the keyboard only.
        await page.goto('/account/hosting/new');
        await waitForHydration(page);
        await page.getByRole('combobox', { name: 'Find the address' }).focus();
        await expect(usedBefore(page)).toHaveText(['Freedom Park, 1 Hospital Road, Lagos, Nigeria']);
        await page.keyboard.press('ArrowDown');
        await page.keyboard.press('Enter');
        await expect(page.getByLabel('Venue (optional)')).toHaveValue('Freedom Park');
        await expect(page.getByLabel('Street and number (optional)')).toHaveValue('1 Hospital Road');
        await expect(page.getByRole('combobox', { name: 'Town or city' })).toHaveValue(/^Lagos, .*Nigeria$/);
        await page.getByLabel('Title').fill(second);
        await page.getByLabel('Description').fill('Guitars.');
        await page.getByLabel('Kind of event').selectOption('music');
        await page.getByLabel('Starts').fill(`${day}T20:00`);
        await page.getByLabel('Ends').fill(`${day}T22:00`);
        await page.getByRole('button', { name: 'Create event' }).click();
        await expect(page).toHaveURL(/created=1$/);

        await page.goto('/account/hosting');
        const comingUp = page.getByRole('region', { name: 'Coming up' });
        await expect(comingUp.getByRole('link', { name: second, exact: true })).toBeVisible();
        await comingUp.getByRole('link', { name: `Edit ${first}` }).click();
        await expect(page).toHaveURL(new RegExp(`${editPath}$`));
        await waitForHydration(page);

        // Edit it, and add a cover.
        await expect(page.getByLabel('Starts')).toHaveValue(`${day}T18:00`);
        await page.getByLabel('Title').fill(`${first} live`);
        await page.getByLabel('Starts').fill(`${day}T19:00`);
        await page.getByRole('button', { name: 'Save changes' }).click();
        await expect(page.getByText('Event saved.')).toBeVisible();
        const cover = page.getByRole('region', { name: 'Cover image' });
        await cover.locator('input[type="file"]').setInputFiles(noisePng(1200, 800));
        await cover.getByRole('button', { name: 'Upload' }).click();
        await expect(cover.getByText('Cover image updated.')).toBeVisible();

        await page.goto(eventPath);
        await expect(page.getByRole('heading', { level: 1, name: `${first} live` })).toBeVisible();
        await expect(page.getByText(/, 19:00 to 23:00 local time$/).first()).toBeVisible();
        const image = main.locator('img[src^="/media/"]').first();
        await expect(image).toBeVisible();
        expect(await image.evaluate((element: HTMLImageElement) => element.decode().then(() => element.naturalWidth))).toBeGreaterThan(0);

        // Neither Django nor the address service is ever asked by the browser.
        expect(elsewhere).toEqual([]);

        // Another member can read the event, but not edit it or see its address in their own form.
        const other = await (await newProjectContext(browser)).newPage();
        await signIn(other, createTestUser('guest'), '/account/hosting/new');
        await other.getByRole('combobox', { name: 'Find the address' }).pressSequentially('freedom');
        await expect(other.getByText(/Address search is not available right now/)).toBeVisible();
        await expect(usedBefore(other)).toHaveCount(0);
        await other.goto(eventPath);
        await expect(other.getByRole('heading', { level: 1, name: `${first} live` })).toBeVisible();
        await expect(other.getByRole('link', { name: 'Edit event' })).toHaveCount(0);
        expect((await other.goto(editPath))?.status()).toBe(404);
        await other.context().close();
    });
});

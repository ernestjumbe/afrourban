import { expect, test, type Browser } from '@playwright/test';

import { createTestUser, djangoManage, djangoSkipReason, newProjectContext, signIn, waitForHydration } from './support/django';
import { listingsEnabled, listingsSkipReason } from './support/features';

test('signed out, the bookmarked events lead to the login and back', async ({ page }) => {
    test.skip(!listingsEnabled, listingsSkipReason);
    await page.goto('/account/events');
    await expect(page).toHaveURL(/\/login\?callbackUrl=%2Faccount%2Fevents$/);
});

test.describe('with Django', () => {
    test.skip(!djangoManage, djangoSkipReason);
    test.skip(!listingsEnabled, listingsSkipReason);
    test.describe.configure({ timeout: 120_000 });

    async function newMember(browser: Browser, label: string, path: string) {
        const user = createTestUser(label);
        const page = await (await newProjectContext(browser)).newPage();
        await signIn(page, user, path);

        return { page, username: user.username };
    }

    test('bookmark an event, find it again, remove it, and nobody else sees it', async ({ browser }) => {
        const { page, username } = await newMember(browser, 'keeper', '/events');
        const profile = `/members/${username}`;
        const main = page.getByRole('main');
        const section = page.getByRole('region', { name: 'Saved events' });

        // A new member has none.
        await page.goto(profile);
        await expect(section.getByText('You have not bookmarked any events yet.')).toBeVisible();

        // Bookmark from the weekly list.
        await page.goto('/events');
        await waitForHydration(page);
        const block = page.locator('.week-event').first();
        const title = (await block.locator('.week-event__title').innerText()).trim();
        const add = main.getByRole('button', { name: `Bookmark ${title}`, exact: true });
        const remove = main.getByRole('button', { name: `Bookmarked ${title}. Remove bookmark`, exact: true });
        await block.click();
        await add.click();
        await expect(remove).toBeFocused();

        // Closing and opening the details keeps the new state.
        await block.click();
        await expect(remove).toHaveCount(0);
        await block.click();
        await expect(remove).toBeVisible();

        // The event's own page knows it.
        await page.getByRole('link', { name: `See full details of ${title}`, exact: true }).click();
        await expect(page).toHaveURL(/\/events\/\d+$/);
        await expect(remove).toBeVisible();

        // So do the profile and the full list.
        await page.goto(profile);
        await expect(section.getByText('Only you see this.')).toBeVisible();
        await expect(section.getByRole('link', { name: title, exact: true })).toBeVisible();

        // Another member sees no sign of it, while the bookmark exists.
        const other = await newMember(browser, 'visitor', '/quizzes');
        await other.page.goto(profile);
        await expect(other.page.getByRole('heading', { level: 1, name: username })).toBeVisible();
        await expect(other.page.getByRole('main').getByText(/bookmark/i)).toHaveCount(0);
        await other.page.goto('/account/events');
        await expect(other.page.getByText('You have not bookmarked any events yet.')).toBeVisible();

        // After removing it, the row stays until the page is loaded again.
        await page.goto('/account/events');
        await waitForHydration(page);
        const row = page.getByRole('region', { name: 'Coming up' }).getByRole('link', { name: title, exact: true });
        await expect(row).toBeVisible();
        await main.getByRole('button', { name: `Remove ${title} from your saved events`, exact: true }).click();
        await expect(main.getByRole('button', { name: `Undo removing ${title}`, exact: true })).toBeFocused();
        await expect(row).toBeVisible();
        await page.reload();
        await expect(page.getByText('You have not bookmarked any events yet.')).toBeVisible();
        await expect(row).toHaveCount(0);
    });
});

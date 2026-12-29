import { expect, test, type Browser } from '@playwright/test';

import { createTestUser, djangoManage, djangoSkipReason, newProjectContext, signIn, waitForHydration } from './support/django';

/* Quiz bookmarks are open while events are switched off, so nothing here asks for that switch. */

test('signed out, the saved quizzes lead to the login and back', async ({ page }) => {
    await page.goto('/account/quizzes');
    await expect(page).toHaveURL(/\/login\?callbackUrl=%2Faccount%2Fquizzes$/);
});

test.describe('with Django', () => {
    test.skip(!djangoManage, djangoSkipReason);
    test.describe.configure({ timeout: 120_000 });

    async function newMember(browser: Browser, label: string, path: string) {
        const user = createTestUser(label);
        const page = await (await newProjectContext(browser)).newPage();
        await signIn(page, user, path);

        return { page, username: user.username };
    }

    test('bookmark a quiz, find it again, remove it, and nobody else sees it', async ({ browser }) => {
        const { page, username } = await newMember(browser, 'saver', '/quizzes');
        const profile = `/members/${username}`;
        const main = page.getByRole('main');
        const section = page.getByRole('region', { name: 'Saved quizzes' });
        const none = page.getByText('You have no saved quizzes yet.');

        // A new member has none.
        await page.goto(profile);
        await expect(section.getByText('You have no saved quizzes yet.')).toBeVisible();

        // Bookmark on the page of a quiz.
        await section.getByRole('link', { name: 'Find a quiz' }).click();
        await expect(page).toHaveURL(/\/quizzes$/);
        await main.locator('a[href^="/quizzes/"]:not([href="/quizzes/join"])').first().click();
        await expect(page).toHaveURL(/\/quizzes\/\d+$/);
        await waitForHydration(page);
        const title = (await main.getByRole('heading', { level: 1 }).innerText()).trim();
        await main.getByRole('button', { name: `Bookmark ${title}`, exact: true }).click();
        const bookmarked = main.getByRole('button', { name: `Bookmarked ${title}. Remove bookmark`, exact: true });
        await expect(bookmarked).toBeFocused();
        await page.reload();
        await expect(bookmarked).toBeVisible();

        // The profile knows it.
        await page.goto(profile);
        await expect(section.getByText('Only you see this.')).toBeVisible();
        await expect(section.getByRole('link', { name: title, exact: true })).toBeVisible();

        // Another member sees no sign of it, while the bookmark exists.
        const other = await newMember(browser, 'visitor', '/quizzes');
        await other.page.goto(profile);
        await expect(other.page.getByRole('heading', { level: 1, name: username })).toBeVisible();
        await expect(other.page.getByText(/saved quizzes|bookmark/i)).toHaveCount(0);
        await other.page.goto('/account/quizzes');
        await expect(other.page.getByText('You have no saved quizzes yet.')).toBeVisible();

        // After removing it, the row stays, and a wrong press can be undone.
        await page.goto('/account/quizzes');
        await waitForHydration(page);
        const row = section.getByRole('link', { name: title, exact: true });
        const remove = main.getByRole('button', { name: `Remove ${title} from your saved quizzes`, exact: true });
        const undo = main.getByRole('button', { name: `Undo removing ${title}`, exact: true });
        await remove.click();
        await expect(undo).toBeFocused();
        await expect(row).toBeVisible();
        await undo.click();
        await expect(remove).toBeFocused();
        await page.reload();
        await waitForHydration(page);
        await remove.click();
        await expect(undo).toBeVisible();
        await page.reload();
        await expect(none).toBeVisible();
        await expect(row).toHaveCount(0);
    });
});

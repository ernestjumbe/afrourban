import { expect, test, type Browser, type Page } from '@playwright/test';

import { createTestUser, djangoManage, djangoSkipReason, newProjectContext, signIn } from './support/django';

test.describe('signed out', () => {
    test('the join page asks to log in and keeps the address', async ({ page }) => {
        await page.goto('/quizzes/join');
        await expect(page.getByRole('heading', { level: 1, name: 'Join a game' })).toBeVisible();
        await expect(page.getByRole('main').getByRole('link', { name: 'Log in' })).toHaveAttribute('href', '/login?callbackUrl=%2Fquizzes%2Fjoin');
    });

    test('a game link asks to log in, keeps the address and names nobody', async ({ page }) => {
        await page.goto('/quizzes/games/k7mpq4');
        await expect(page.getByRole('link', { name: 'Log in to join' })).toHaveAttribute('href', '/login?callbackUrl=%2Fquizzes%2Fgames%2FK7MPQ4');
        await expect(page.getByText('open this link again')).toBeVisible();
        await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', /noindex/);
        expect((await page.request.get('/quizzes/games/K7MPQ4/story')).status()).toBe(404);
        expect((await page.request.post('/quizzes/games/K7MPQ4/sync')).status()).toBe(401);
    });
});

test.describe('with Django', () => {
    test.skip(!djangoManage, djangoSkipReason);
    test.describe.configure({ timeout: 180_000 });

    async function newPlayer(browser: Browser, label: string): Promise<{ page: Page; username: string }> {
        const user = createTestUser(label);
        const page = await (await newProjectContext(browser)).newPage();
        await signIn(page, user, '/quizzes');

        return { page, username: user.username };
    }

    /** The host opens a lobby for the first quiz in the list and returns the code. */
    async function openLobby(page: Page): Promise<string> {
        await page.locator('.quiz-list a.block-link, .quiz-list a').first().click();
        await page.getByRole('button', { name: 'Play with others' }).click();
        await expect(page).toHaveURL(/\/quizzes\/games\/[A-Z2-9]{6}$/);

        return page.url().slice(-6);
    }

    async function join(page: Page, code: string) {
        await page.goto('/quizzes/join');
        await page.getByLabel('Game code').fill(`${code.slice(0, 3)} ${code.slice(3)}`.toLowerCase());
        await page.getByRole('button', { name: 'Find the game' }).click();
        await page.getByRole('button', { name: 'Join', exact: true }).click();
        await expect(page.getByRole('heading', { name: /of 6 players/ })).toBeVisible();
    }

    /** Answer every question that opens until the ranking shows. */
    async function playToTheEnd(page: Page, choice: number) {
        const ranking = page.getByRole('list', { name: 'Ranking' });

        for (;;) {
            const open = page.locator('button.answer[aria-disabled="false"]').nth(choice);
            await expect(open.or(ranking).first()).toBeVisible({ timeout: 40_000 });

            if (await ranking.isVisible()) {
                return;
            }

            await open.click();
            await expect(page.getByText(/^Your answer is in\./).or(page.getByText(/ in \d+ seconds?$| is coming$/)).or(ranking).first()).toBeVisible();
        }
    }

    test('two people play a game and see one ranking and their own answers', async ({ browser }) => {
        const [host, guest] = await Promise.all([newPlayer(browser, 'host'), newPlayer(browser, 'guest')]);
        const code = await openLobby(host.page);
        await expect(host.page.getByRole('button', { name: 'Start the quiz' })).toBeDisabled();

        await join(guest.page, code);
        await expect(host.page.locator('.game-seat__name', { hasText: guest.username })).toBeVisible();
        await host.page.getByRole('button', { name: 'Start the quiz' }).click();

        // Both see the same question, and a reload during it changes nothing.
        const heading = (page: Page) => page.getByRole('main').locator('h1');
        await expect(host.page.getByRole('timer')).toBeVisible({ timeout: 10_000 });
        await expect(guest.page.getByRole('timer')).toBeVisible();
        const question = await heading(host.page).textContent();
        await expect(heading(guest.page)).toHaveText(question!);
        await guest.page.reload();
        await expect(heading(guest.page)).toHaveText(question!);

        await Promise.all([playToTheEnd(host.page, 0), playToTheEnd(guest.page, 1)]);

        const rows = (page: Page) => page.getByRole('list', { name: 'Ranking' }).getByRole('listitem');
        await expect(rows(host.page)).toHaveCount(2);
        const names = async (page: Page) => (await rows(page).locator('.game-rank__name').allTextContents()).join();
        expect(await names(host.page)).toBe(await names(guest.page));

        for (const { page } of [host, guest]) {
            await expect(page.getByRole('heading', { name: 'Your answers' })).toBeVisible();
            await expect(page.getByText('Right answer').or(page.getByText('Your answer, right')).first()).toBeVisible();
            await expect(page.getByRole('img', { name: /^Picture of the ranking/ })).toBeVisible();
            await expect(page.getByRole('link', { name: 'Save image' })).toHaveAttribute('download', /\.png$/);
        }

        // The result is on the quiz's page and leads back to the game.
        await guest.page.getByRole('link', { name: 'Back to the quiz' }).click();
        await guest.page.getByRole('listitem').filter({ hasText: 'Played with others' }).getByRole('link').click();
        await expect(guest.page).toHaveURL(new RegExp(`/quizzes/games/${code}$`));
    });

    test('a removed player cannot come back, and leaving during play ends it for that player only', async ({ browser }) => {
        const [host, guest, third] = await Promise.all([newPlayer(browser, 'host'), newPlayer(browser, 'guest'), newPlayer(browser, 'third')]);
        const code = await openLobby(host.page);
        await join(guest.page, code);
        await join(third.page, code);

        const row = host.page.locator('.game-seat').filter({ hasText: third.username });
        await row.getByRole('button', { name: /^Manage/ }).click();
        await row.getByRole('button', { name: /^Remove from the game/ }).click();
        await expect(third.page.getByText(/The host took you out of this game/)).toBeVisible();
        await expect(host.page.getByRole('heading', { name: '2 of 6 players' })).toBeVisible();

        await host.page.getByRole('button', { name: 'Start the quiz' }).click();
        await expect(host.page.getByRole('timer')).toBeVisible({ timeout: 10_000 });
        await host.page.getByText('Leave game', { exact: true }).click();
        await host.page.getByRole('button', { name: 'Yes, leave the game' }).click();
        await expect(host.page).toHaveURL(/\/quizzes\/\d+$/);
        await host.page.goto(`/quizzes/games/${code}`);
        await expect(host.page.getByText(/You left this game/)).toBeVisible();

        await playToTheEnd(guest.page, 0);
        await expect(guest.page.getByText('Left the game')).toBeVisible();
        await expect(guest.page.getByRole('heading', { name: /^(You won|Nobody got one right)$/ })).toBeVisible();
    });
});

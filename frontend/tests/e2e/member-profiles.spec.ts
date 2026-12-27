import { expect, test, type Browser, type Page } from '@playwright/test';

import { createTestUser, djangoManage, djangoSkipReason, newProjectContext, signIn } from './support/django';

test.describe('signed out', () => {
    test('a profile asks to log in, keeps the address and names nobody', async ({ page }) => {
        await page.goto('/members/amara');
        await expect(page.getByRole('main').getByRole('link', { name: 'Log in' })).toHaveAttribute('href', '/login?callbackUrl=%2Fmembers%2Famara');
        await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', /noindex/);
        expect(await page.title()).not.toMatch(/amara/i);
    });

    test('notifications lead to the login and back', async ({ page }) => {
        await page.goto('/notifications');
        await expect(page).toHaveURL(/\/login\?callbackUrl=%2Fnotifications$/);
        await expect(page.getByRole('link', { name: /^Notifications/ })).toHaveCount(0);
        expect((await page.request.get('/api/notifications/count')).status()).toBe(204);
    });
});

test.describe('with Django', () => {
    test.skip(!djangoManage, djangoSkipReason);
    test.describe.configure({ timeout: 180_000 });

    async function newMember(browser: Browser, label: string, dateOfBirth?: string): Promise<{ page: Page; username: string }> {
        const user = createTestUser(label, dateOfBirth);
        const page = await (await newProjectContext(browser)).newPage();
        await signIn(page, user, '/quizzes');

        return { page, username: user.username };
    }

    async function setPrivacy(page: Page, label: string) {
        await page.goto('/account/privacy');
        await page.getByRole('checkbox', { name: label }).check();
        await page.getByRole('button', { name: 'Save privacy' }).click();
        await expect(page.getByRole('main').getByRole('status').filter({ hasText: /saved/i })).toBeVisible();
    }

    const bell = (page: Page) => page.getByRole('link', { name: /^Notifications/ });

    async function playToTheEnd(page: Page) {
        const ranking = page.getByRole('list', { name: 'Ranking' });
        const open = page.locator('button.answer[aria-disabled="false"]').first();

        for (;;) {
            await expect(open.or(ranking).first()).toBeVisible({ timeout: 40_000 });

            if (await ranking.isVisible()) {
                return;
            }

            await open.click();
            await expect(page.getByText(/^Your answer is in\./).or(page.getByText(/ in \d+ seconds?$| is coming$/)).or(ranking).first()).toBeVisible();
        }
    }

    test('follow a private member, play by invite, see the quiz on the profile, then block', async ({ browser }) => {
        const [host, guest] = await Promise.all([newMember(browser, 'host'), newMember(browser, 'guest')]);
        const profile = `/members/${host.username}`;

        // The host is private, so the guest has to ask.
        await setPrivacy(host.page, 'Private profile');
        await guest.page.goto(profile);
        await expect(guest.page.getByText('This profile is private.')).toBeVisible();
        await guest.page.getByRole('button', { name: `Ask to follow ${host.username}` }).click();
        await expect(guest.page.getByRole('button', { name: /^Requested/ })).toBeFocused();

        // The host sees it on the bell, and accepts from the notification.
        await host.page.goto('/quizzes');
        await expect(bell(host.page)).toHaveAccessibleName('Notifications, 1 unread');
        await bell(host.page).click();
        await expect(bell(host.page)).toHaveAccessibleName('Notifications');
        await host.page.getByRole('button', { name: `Accept ${guest.username}` }).click();
        await expect(host.page.getByText(`${guest.username} follows you now.`)).toBeVisible();

        // Invite from the lobby. The guest joins from the notification.
        await host.page.goto('/quizzes');
        await host.page.locator('.quiz-list a').first().click();
        await expect(host.page).toHaveURL(/\/quizzes\/\d+$/);
        const title = await host.page.getByRole('heading', { level: 1 }).textContent();
        await host.page.getByRole('button', { name: 'Play with others' }).click();
        await host.page.getByText('Invite followers').click();
        await host.page.getByRole('button', { name: `Invite ${guest.username}` }).click();
        await expect(host.page.getByRole('list', { name: 'Followers' }).getByText('Invited')).toBeFocused();

        await guest.page.goto('/notifications');
        await guest.page.getByRole('link', { name: `Go to the game of ${host.username}` }).click();
        await guest.page.getByRole('button', { name: 'Join', exact: true }).click();
        await expect(host.page.getByRole('heading', { name: '2 of 6 players' })).toBeVisible();
        await host.page.getByRole('button', { name: 'Start the quiz' }).click();
        await Promise.all([playToTheEnd(host.page), playToTheEnd(guest.page)]);

        // The host does not follow the guest yet; the guest already follows the host.
        await host.page.getByRole('button', { name: `Follow ${guest.username}` }).click();
        await expect(host.page.getByRole('button', { name: `Following ${guest.username}. Stop following` })).toBeVisible();
        await expect(guest.page.getByRole('heading', { name: 'Your answers' })).toBeVisible();
        await expect(guest.page.getByRole('heading', { name: 'Follow the people you played with' })).toHaveCount(0);

        // Nothing is shown until the host turns it on.
        const played = guest.page.getByRole('region', { name: 'Quizzes played with others' });
        await guest.page.goto(profile);
        await expect(guest.page.getByRole('button', { name: /^Following/ })).toBeVisible();
        await expect(played).toHaveCount(0);
        await setPrivacy(host.page, 'Quizzes played with others');
        await guest.page.reload();
        await expect(played.getByRole('link', { name: title! })).toBeVisible();

        // After a block, the host is gone for the guest, like someone who was never there.
        await host.page.goto(`/members/${guest.username}`);
        await host.page.getByText(/^More/).click();
        await host.page.getByRole('button', { name: `Block ${guest.username}` }).click();
        await expect(host.page).toHaveURL(/\/account\/privacy#blocked$/);
        await expect(host.page.getByRole('button', { name: `Unblock ${guest.username}` })).toBeVisible();
        expect((await guest.page.goto(profile))?.status()).toBe(404);
        await guest.page.goto(`/search?q=${host.username}&type=people`);
        await expect(guest.page.getByRole('main').getByRole('link', { name: host.username })).toHaveCount(0);
    });

    test('a member under 18 is private and cannot change it', async ({ browser }) => {
        const young = await newMember(browser, 'young', `${new Date().getUTCFullYear() - 15}-01-01`);

        await young.page.goto('/account/privacy');
        await expect(young.page.getByRole('checkbox', { name: 'Private profile' })).toBeChecked();
        await expect(young.page.getByRole('checkbox', { name: 'Private profile' })).toBeDisabled();
        await expect(young.page.getByText('Profiles are private until you are 18.')).toBeVisible();

        // Turning a part on still works, and leaves the profile private.
        await setPrivacy(young.page, 'Quizzes played alone');
        await expect(young.page.getByRole('checkbox', { name: 'Private profile' })).toBeChecked();
    });
});

import { expect, test } from '@playwright/test';

test('homepage says what AfroUrban is and asks for a login once', async ({ page }) => {
    await page.goto('/');

    await expect(page.getByRole('heading', { level: 1, name: '54 countries. How many do you know?' })).toBeVisible();
    await expect(page.getByRole('main').getByRole('link', { name: 'Log in' })).toHaveCount(1);
    // The question comes from Django; without one the topics stand in.
    await expect(page.getByText('Question of the day').or(page.getByRole('list', { name: 'Topics' }))).toBeVisible();
    await expect(page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'AfroUrban' })).toHaveAttribute('href', '/');
    await expect(page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'Quizzes' })).toHaveAttribute('href', '/quizzes');
});

test('homepage stays usable on a mobile viewport', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/');

    await expect(page.getByRole('button', { name: 'Open navigation menu' })).toBeVisible();

    const fitsViewport = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);

    expect(fitsViewport).toBe(true);
});

test('homepage remains usable without backend content requests', async ({ page }) => {
    await page.route('**/api/**', async (route) => {
        await route.abort();
    });

    await page.goto('/');

    await expect(page.getByRole('heading', { level: 1, name: '54 countries. How many do you know?' })).toBeVisible();
    await expect(page.getByRole('main').getByRole('link', { name: 'Log in' })).toHaveCount(1);
    await expect(page.getByRole('navigation', { name: 'Primary' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Organizations' })).toHaveCount(0);
});

test('every main menu link opens its page', async ({ page }) => {
    for (const name of ['Quizzes', 'Events', 'Businesses']) {
        await page.goto('/');
        await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name }).click();

        await expect(page.getByRole('heading', { level: 1, name })).toBeVisible();
    }
});

test('the lists ask signed-out visitors to log in', async ({ page }) => {
    for (const path of ['/quizzes', '/events', '/businesses']) {
        await page.goto(path);

        await expect(page.getByRole('main').getByRole('link', { name: 'Log in' })).toHaveAttribute(
            'href',
            `/login?callbackUrl=${encodeURIComponent(path)}`,
        );
    }
});

test('the day theme is kept after a reload', async ({ page }) => {
    await page.goto('/');

    await expect(async () => {
        await page.getByRole('button', { name: 'Switch to light theme' }).click({ timeout: 1000 });
        await expect(page.locator('html')).toHaveAttribute('data-theme', 'light', { timeout: 1000 });
    }).toPass();

    await page.reload();

    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
    await expect(page.getByRole('button', { name: 'Switch to dark theme' })).toBeVisible();
});

// `notFound()` in a dynamic route makes React rebuild <html> in the browser, where the head script does not run again.
test('the day theme is kept on a missing legal page', async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem('afrourban-theme', 'light'));
    await page.goto('/legal/refunds');

    await expect(page.getByRole('button', { name: 'Switch to dark theme' })).toBeVisible();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
});

test('the phone menu opens, closes with Escape and leads to a page', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/');

    const menu = page.getByRole('navigation', { name: 'Mobile primary' });

    await expect(async () => {
        await page.getByRole('button', { name: 'Open navigation menu' }).click({ timeout: 1000 });
        await expect(menu).toBeVisible({ timeout: 1000 });
    }).toPass();

    await page.keyboard.press('Escape');
    await expect(menu).toBeHidden();

    await page.getByRole('button', { name: 'Open navigation menu' }).click();
    await menu.getByRole('link', { name: 'Events' }).click();
    await expect(page.getByRole('heading', { level: 1, name: 'Events' })).toBeVisible();
    await expect(menu).toBeHidden();
});

test('search opens on the text field and says there is nothing to find yet', async ({ page }) => {
    await page.goto('/');

    await expect(async () => {
        await page.getByRole('button', { name: 'Open search' }).click({ timeout: 1000 });
        await expect(page.getByRole('dialog', { name: 'Search' })).toBeVisible({ timeout: 1000 });
    }).toPass();

    await page.keyboard.type('jollof');
    await expect(page.getByText(/Nothing to show for “jollof”/)).toBeVisible();

    await page.keyboard.press('Escape');
    await expect(page.getByRole('dialog', { name: 'Search' })).toHaveCount(0);
});

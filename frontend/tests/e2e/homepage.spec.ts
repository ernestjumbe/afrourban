import { expect, test } from '@playwright/test';

import { listingsEnabled } from './support/features';

const openSections = ['Quizzes', ...(listingsEnabled ? ['Events', 'Brand Spaces'] : [])];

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
    await expect(page.getByRole('link', { name: 'Your Brand Spaces' })).toHaveCount(0);
});

test('every main menu link opens its page', async ({ page }) => {
    for (const name of openSections) {
        await page.goto('/');
        await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name }).click();

        await expect(page.getByRole('heading', { level: 1, name })).toBeVisible();
    }
});

test('events and Brand Spaces cannot be reached while they are switched off', async ({ page, request }) => {
    test.skip(listingsEnabled, 'They are switched on.');

    await page.goto('/');
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await expect(page.locator('body')).not.toContainText(/events|brand space/i);

    for (const path of ['/events', '/events/1', '/brand-spaces', '/account/events', '/account/hosting/new', '/account/brand-spaces']) {
        const response = await page.goto(path);

        expect(response?.status(), path).toBe(404);
        await expect(page.getByRole('heading', { level: 1, name: 'Page not found' })).toBeVisible();
    }

    for (const image of ['events', 'events/1', 'brand-spaces', 'brand-spaces/1']) {
        expect((await request.get(`/og/${image}.png`)).status(), image).toBe(404);
    }
});

test('the lists ask signed-out visitors to log in', async ({ page }) => {
    for (const path of openSections.map((name) => `/${name.toLowerCase().replace(' ', '-')}`)) {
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
    await menu.getByRole('link', { name: 'Quizzes' }).click();
    await expect(page.getByRole('heading', { level: 1, name: 'Quizzes' })).toBeVisible();
    await expect(menu).toBeHidden();
});

test('search opens on the words field, goes to the results page and keeps the search through login', async ({ page }) => {
    await page.goto('/');

    const dialog = page.getByRole('dialog', { name: 'Search' });
    const open = () =>
        expect(async () => {
            await page.getByRole('button', { name: 'Open search' }).click({ timeout: 1000 });
            await expect(dialog).toBeVisible({ timeout: 1000 });
        }).toPass();

    await open();
    await page.keyboard.press('Escape');
    await expect(dialog).toHaveCount(0);

    await open();
    await page.keyboard.type('jollof');

    let query = '/search?q=jollof';

    if (listingsEnabled) {
        await expect(dialog.getByLabel('From')).toBeHidden();
        await dialog.getByLabel('Town, city or country').fill('Leeds');
        await dialog.getByLabel('When').selectOption('Choose dates');
        await dialog.getByLabel('From').fill('2099-01-10');
        query += '&place=Leeds&date=custom&from=2099-01-10';
    }

    await dialog.getByRole('button', { name: 'Search', exact: true }).click();

    await expect(page).toHaveURL((url) => `${url.pathname}${url.search}`.startsWith(query));
    await expect(dialog).toHaveCount(0);
    await expect(page.getByRole('main').getByRole('link', { name: 'Log in' })).toHaveAttribute(
        'href',
        `/login?callbackUrl=${encodeURIComponent(query)}`,
    );
});

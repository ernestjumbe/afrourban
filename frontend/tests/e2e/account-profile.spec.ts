import { expect, test } from '@playwright/test';

import { createTestUser, djangoManage, djangoSkipReason, noisePng, signIn, tinyPng, trackCrossOriginRequests } from './support/django';

test.describe('account profile', () => {
    test('sends signed-out visitors to login with a return path', async ({ page }) => {
        await page.goto('/account/profile');

        await expect(page).toHaveURL(/\/login\?callbackUrl=%2Faccount%2Fprofile$/);
    });

    test.describe('with Django', () => {
        test.skip(!djangoManage, djangoSkipReason);

        test('edits the profile and avatar without the browser calling Django', async ({ page, baseURL }) => {
            const user = createTestUser('profile');
            const crossOrigin = trackCrossOriginRequests(page, new URL(baseURL ?? '').origin);

            await signIn(page, user, '/account/profile');

            // Set at registration, and only staff can change it afterwards.
            await expect(page.getByText('1 January 1990')).toBeVisible();
            await expect(page.locator('[name="date_of_birth"]')).toHaveCount(0);

            await page.getByLabel('Display name').fill('Ama Owusu');
            await page.getByLabel('Bio').fill('Curating Lagos sounds.');
            await expect(page.getByText('22/500')).toBeVisible();
            await page.getByRole('button', { name: 'Save profile' }).click();

            await expect(page.getByText('Profile saved.')).toBeVisible();
            await expect(page.getByRole('heading', { level: 2, name: 'Ama Owusu' })).toBeVisible();

            const avatar = page.locator('fieldset', { hasText: 'Avatar' });

            await avatar.locator('input[type="file"]').setInputFiles(tinyPng);
            await avatar.getByRole('button', { name: 'Upload' }).click();
            await expect(avatar.getByText(/avatar (updated|uploaded)/i)).toBeVisible();

            page.once('dialog', (dialog) => dialog.accept());
            await avatar.getByRole('button', { name: 'Remove' }).click();
            await expect(avatar.getByRole('button', { name: 'Remove' })).toHaveCount(0);

            await page.reload();
            await expect(page.getByLabel('Display name')).toHaveValue('Ama Owusu');
            expect(crossOrigin).toEqual([]);
        });

        test('sends a picture over 5 MB, replaces it and says why others are refused', async ({ page }) => {
            const user = createTestUser('picture');
            await signIn(page, user, '/account/profile');

            const avatar = page.locator('fieldset', { hasText: 'Avatar' });
            const file = avatar.locator('input[type="file"]');
            const upload = avatar.getByRole('button', { name: 'Upload' });
            const picture = avatar.getByRole('img', { name: 'Current avatar' });

            await expect(avatar.getByText('JPEG, PNG or WebP, up to 10 MB.')).toBeVisible();

            // Refused before anything is sent.
            const tooLarge = Buffer.alloc(10 * 1024 * 1024 + 1);
            await file.setInputFiles({ name: 'large.png', mimeType: 'image/png', buffer: tooLarge });
            await expect(avatar.getByText('Images must be 10 MB or smaller.')).toBeVisible();
            await expect(upload).toBeDisabled();

            // Refused by the server, which looks inside the file.
            await file.setInputFiles({ name: 'text.png', mimeType: 'image/png', buffer: Buffer.from('Just text.') });
            await upload.click();
            await expect(avatar.getByText('Use a JPEG, PNG or WebP image.')).toBeVisible();
            await expect(picture).toHaveCount(0);

            const large = noisePng(1500, 1500);
            expect(large.buffer.length).toBeGreaterThan(5 * 1024 * 1024);
            await file.setInputFiles(large);
            await upload.click();
            await expect(avatar.getByText(/avatar updated/i)).toBeVisible();
            await expect(picture).toBeVisible();
            const first = await picture.getAttribute('src');
            expect(await picture.evaluate((image: HTMLImageElement) => image.decode().then(() => image.naturalWidth))).toBeGreaterThan(0);

            await file.setInputFiles(noisePng(60, 40));
            await upload.click();
            await expect(picture).not.toHaveAttribute('src', first ?? '');
            await expect(avatar.getByText(/avatar updated/i)).toBeVisible();
        });

        for (const theme of ['dark', 'light']) {
            test(`adds a picture with the keyboard only, in the ${theme} theme`, async ({ page }) => {
                await page.addInitScript((value) => localStorage.setItem('afrourban-theme', value), theme);
                const user = createTestUser('keyboard');
                await signIn(page, user, '/account/profile');

                await expect(page.locator('html')).toHaveAttribute('data-theme', theme);

                const avatar = page.locator('fieldset', { hasText: 'Avatar' });
                const file = avatar.locator('input[type="file"]');
                await file.focus();

                const chooser = page.waitForEvent('filechooser');
                await page.keyboard.press('Enter');
                await (await chooser).setFiles(tinyPng);
                await page.keyboard.press('Tab');
                await expect(avatar.getByRole('button', { name: 'Upload' })).toBeFocused();
                await page.keyboard.press('Enter');

                await expect(avatar.getByText(/avatar updated/i)).toBeVisible();
            });
        }
    });
});

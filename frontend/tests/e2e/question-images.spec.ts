import { randomBytes } from 'node:crypto';

import { expect, test, type Page } from '@playwright/test';

import { createTestUser, djangoManage, djangoShell, djangoSkipReason, signIn } from './support/django';

test.describe('with Django', () => {
    test.skip(!djangoManage, djangoSkipReason);
    // One worker for all tests, because they share the quizzes.
    test.describe.configure({ mode: 'default', timeout: 120_000 });

    const id = `q${randomBytes(5).toString('hex')}`;
    const description = `A striped cloth ${id}`;
    const credit = `Photo: Weaver ${id}`;
    const quizIds = { slow: 0, fast: 0, tiny: 0 };

    // Quizzes of this test's own. They are old, because other tests play the newest quiz.
    test.beforeAll(() => {
        const output = djangoShell(`
from datetime import datetime, timezone
from io import BytesIO
from PIL import Image
from apps.images.processing import image_process
from apps.images.storage import image_name_new, image_save
from apps.quizzes.models import Choice, Question, Quiz, QuizQuestion, Tag
from apps.users.models import CustomUser

author = CustomUser.objects.create_user(email="images.${id}@example.test", username="images_${id}")
topic = Tag.objects.filter(slug="music", kind="topic").first() or Tag.objects.create(name="Music", slug="music", kind="topic", colour="music")
for key, seconds, size in (("slow", 90, (2400, 1200)), ("fast", 8, (2400, 1200)), ("tiny", 90, (120, 90))):
    data = BytesIO()
    Image.linear_gradient("L").resize(size).convert("RGB").save(data, "PNG")
    quiz = Quiz.objects.create(title=f"Cloth {key} ${id}", question_count=2, is_published=True, created_by=author)
    quiz.tags.set([topic])
    for number in range(3):  # One more than a round asks, or no attempt can start.
        name = image_name_new(kind="quiz_question")
        image_save(name=name, image=image_process(data=data.getvalue(), kind="quiz_question"))
        question = Question.objects.create(text=f"Which cloth is {key} {number}?", time_limit_seconds=seconds, is_active=True, created_by=author, image=name, image_description="${description}", image_credit="${credit}")
        for position, text in enumerate(("Kente", "Adire", "Bogolan")):
            Choice.objects.create(question=question, text=text, is_correct=position == 0)
        QuizQuestion.objects.create(quiz=quiz, question=question)
    print(f"{key}={quiz.pk};")
Quiz.objects.filter(created_by=author).update(created_at=datetime(2000, 1, 1, tzinfo=timezone.utc))
`);
        quizIds.slow = Number(/slow=(\d+);/.exec(output)?.[1]);
        quizIds.fast = Number(/fast=(\d+);/.exec(output)?.[1]);
        quizIds.tiny = Number(/tiny=(\d+);/.exec(output)?.[1]);
        expect(quizIds.slow && quizIds.fast && quizIds.tiny).toBeTruthy();
    });

    // The images of deleted questions go to the deletion list, and the daily cleanup deletes the files.
    test.afterAll(() => {
        djangoShell(`
from apps.quizzes.models import Question, Quiz, QuizAttempt
from apps.users.models import CustomUser

QuizAttempt.objects.filter(quiz__created_by__username="images_${id}").delete()
Quiz.objects.filter(created_by__username="images_${id}").delete()
Question.objects.filter(created_by__username="images_${id}").delete()
CustomUser.objects.filter(username="images_${id}").delete()
`);
    });

    const image = (page: Page) => page.getByRole('img', { name: description });
    const enlarge = (page: Page) => page.getByRole('button', { name: 'Enlarge image' });
    const dialog = (page: Page) => page.getByRole('dialog', { name: 'Enlarged image' });
    const answers = (page: Page) => page.locator('button.answer');

    async function start(page: Page, label: string, quizId: number, size?: { width: number; height: number }) {
        // The menu that `signIn` waits for is closed on a phone, so the width changes after it.
        await signIn(page, createTestUser(label), `/quizzes/${quizId}`);
        if (size) {
            await page.setViewportSize(size);
        }
        await page.getByRole('main').getByRole('button', { name: 'Start the quiz' }).click();
        await expect(page).toHaveURL(/\/quizzes\/attempts\/\d+$/);
    }

    for (const [label, size] of [
        ['phone', { width: 390, height: 844 }],
        ['computer', { width: 1280, height: 900 }],
    ] as const) {
        test(`on a ${label}, the answers stay in place, the image enlarges, and the credit comes last`, async ({ page }) => {
            let release = () => {};
            const held = new Promise<void>((resolve) => (release = resolve));
            await page.route('**/images/quiz_question/**', async (route) => {
                await held;
                await route.continue();
            });
            await start(page, label, quizIds.slow, size);

            // FR-10: nothing moves when the image arrives.
            await expect(answers(page).first()).toBeVisible();
            const before = await answers(page).first().boundingBox();
            const loaded = () => image(page).evaluate((element: HTMLImageElement) => element.complete && element.naturalWidth > 0);
            expect(await loaded()).toBe(false);
            release();
            await expect.poll(loaded).toBe(true);
            expect(await answers(page).first().boundingBox()).toEqual(before);
            expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);

            // The larger view: every edge is on the screen, and zooming shows the real size.
            await enlarge(page).click();
            await expect(dialog(page).getByRole('timer')).toHaveText(/^\d+ seconds left$/);
            const large = dialog(page).getByRole('img');
            await dialog(page).getByRole('button', { name: 'Zoom in' }).waitFor();
            const fitted = (await large.boundingBox())!;
            expect(fitted.x).toBeGreaterThanOrEqual(0);
            expect(fitted.x + fitted.width).toBeLessThanOrEqual(size.width);
            expect(fitted.y + fitted.height).toBeLessThanOrEqual(size.height);
            await dialog(page).getByRole('button', { name: 'Zoom in' }).click();
            expect((await large.boundingBox())!.width).toBe(1920);
            const area = dialog(page).getByRole('region');
            expect(await area.evaluate((element) => element.scrollLeft)).toBeGreaterThan(0);
            // Its left edge can be reached.
            await area.evaluate((element) => element.scrollTo(0, 0));
            expect((await large.boundingBox())!.x).toBe(0);

            // FR-16: Escape closes it, focus comes back, and no answer was sent.
            await page.keyboard.press('Escape');
            await expect(dialog(page)).toHaveCount(0);
            await expect(enlarge(page)).toBeFocused();
            await expect(page.getByText('Question 1 of 2')).toBeVisible();

            // FR-19 and FR-20: the credit is nowhere until the end.
            for (const number of [1, 2]) {
                await expect(page.getByText(`Question ${number} of 2`)).toBeVisible();
                expect(await page.content()).not.toContain(credit);
                // Answering far down the page brings the next question and its clock back into view.
                const header = (await page.locator('.site-header').boundingBox())!;
                const clock = (await page.locator('.quiz-play__time').boundingBox())!;
                expect(clock.y).toBeGreaterThanOrEqual(header.y + header.height);
                await expect(answers(page).first()).toBeInViewport();
                await answers(page).first().click();
            }
            await expect(page.getByRole('heading', { name: 'Your answers' })).toBeVisible();
            await expect(page.getByText(credit)).toHaveCount(2);
            await expect(image(page)).toHaveCount(2);
        });
    }

    test('the answers show together with the image on small screens', async ({ page }) => {
        await start(page, 'screens', quizIds.slow);
        await expect(answers(page)).toHaveCount(3);

        for (const [width, height] of [[1280, 720], [1366, 650], [1440, 780], [390, 844], [390, 664], [375, 667]] as const) {
            await page.setViewportSize({ width, height });
            await page.evaluate(() => window.scrollTo(0, 0));

            for (const target of [image(page), enlarge(page), ...(await answers(page).all())]) {
                await expect(target, `${width} by ${height}`).toBeInViewport({ ratio: 1 });
            }

            // The image never lies over the answers or the cloth.
            const shown = (await image(page).boundingBox())!;
            for (const other of [answers(page).first(), page.locator('.quiz-cloth')]) {
                const box = (await other.boundingBox())!;
                expect(shown.y + shown.height <= box.y || shown.x >= box.x + box.width).toBe(true);
            }
        }
    });

    test('a small image is not stretched and has nothing to enlarge', async ({ page }) => {
        await start(page, 'tiny', quizIds.tiny);
        await expect(image(page)).toBeVisible();
        await expect(enlarge(page)).toHaveCount(0);
        expect(await image(page).boundingBox()).toMatchObject({ width: 120, height: 90 });
    });

    test('the larger view closes when the time runs out', async ({ page }) => {
        await start(page, 'late', quizIds.fast);
        await enlarge(page).click();
        await expect(dialog(page)).toBeVisible();
        await expect(page.getByRole('heading', { name: 'Time ran out on this question' })).toBeVisible({ timeout: 15_000 });
        await expect(dialog(page)).toHaveCount(0);
        await expect(image(page)).toHaveCount(0);
    });
});

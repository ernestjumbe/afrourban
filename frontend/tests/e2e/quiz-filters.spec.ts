import { randomBytes } from 'node:crypto';

import { expect, test } from '@playwright/test';

import { createTestUser, djangoManage, djangoShell, djangoSkipReason, signIn } from './support/django';

test('comes back to the same filters after login', async ({ page }) => {
    await page.goto('/quizzes?topic=music&page=2');

    await expect(page.getByRole('main').getByRole('link', { name: 'Log in' })).toHaveAttribute(
        'href',
        `/login?callbackUrl=${encodeURIComponent('/quizzes?topic=music&page=2')}`,
    );
});

test.describe('with Django', () => {
    test.skip(!djangoManage, djangoSkipReason);
    // One worker for both tests, because they share the quizzes.
    test.describe.configure({ mode: 'default', timeout: 120_000 });

    const id = `q${randomBytes(5).toString('hex')}`;
    const easy = `Drums ${id}`;
    const hard = `Strings ${id}`;
    const tag = `Festivals ${id}`;

    // Two quizzes of this test's own, so that seed quizzes stay as they are. They have no questions,
    // so they are old: other tests play the newest quiz.
    test.beforeAll(() => {
        const output = djangoShell(`
from datetime import datetime, timezone
from apps.places.models import Country
from apps.quizzes.models import Quiz, Tag
from apps.users.models import CustomUser

author = CustomUser.objects.create_user(email="quizzes.${id}@example.test", username="quizzes_${id}")
topic = Tag.objects.filter(slug="music", kind="topic").first() or Tag.objects.create(name="Music", slug="music", kind="topic", colour="music")
other = Tag.objects.create(name="${tag}", slug="festivals-${id}", kind="other")
for title, difficulty, tags in (("${easy}", "easy", [topic, other]), ("${hard}", "difficult", [topic, other])):
    quiz = Quiz.objects.create(title=title, difficulty=difficulty, question_count=5, is_published=True, created_by=author)
    quiz.tags.set(tags)
    quiz.countries.set([Country.objects.get(pk="GH")])

Quiz.objects.filter(created_by=author).update(created_at=datetime(2000, 1, 1, tzinfo=timezone.utc))
print("made")
`);
        expect(output).toContain('made');
    });

    test.afterAll(() => {
        djangoShell(`
from apps.quizzes.models import Quiz, Tag
from apps.users.models import CustomUser

Quiz.objects.filter(created_by__username="quizzes_${id}").delete()
Tag.objects.filter(slug="festivals-${id}").delete()
CustomUser.objects.filter(username="quizzes_${id}").delete()
`);
    });

    test('filters, opens a quiz, follows a tag, clears and goes back', async ({ page }) => {
        await signIn(page, createTestUser('filters'), '/quizzes');
        const main = page.getByRole('main');
        const quiz = (name: string) => main.getByRole('link', { name, exact: true });
        const form = main.getByRole('search', { name: 'Filter quizzes' });

        await form.getByLabel('Search for').fill(id);
        await form.getByLabel('Topic').selectOption({ label: 'Music' });
        await form.getByLabel('Place').selectOption({ label: 'West Africa' });
        await form.getByLabel('Difficulty').selectOption({ label: 'Easy' });
        await form.getByRole('button', { name: 'Show quizzes' }).click();

        await expect(page.getByRole('heading', { level: 1, name: '1 quiz' })).toBeVisible();
        await expect(page).toHaveURL(/topic=music&place=west-africa&difficulty=easy/);
        await expect(quiz(hard)).toHaveCount(0);
        await expect(main.getByText('Music quiz, Ghana, easy, 5 questions')).toBeVisible();

        await quiz(easy).click();
        await expect(page.getByRole('heading', { level: 1, name: easy })).toBeVisible();
        await page.getByRole('navigation', { name: 'More like this' }).getByRole('link', { name: tag }).click();

        await expect(page.getByRole('heading', { level: 1, name: '2 quizzes' })).toBeVisible();
        await expect(main.getByText(`Filtered by ${tag}.`)).toBeVisible();
        await expect(main.getByText(`Tagged: ${tag}`)).toBeVisible();
        await expect(quiz(hard)).toBeVisible();

        // The form keeps the tag.
        await form.getByLabel('Difficulty').selectOption({ label: 'Difficult' });
        await form.getByRole('button', { name: 'Show quizzes' }).click();
        await expect(page.getByRole('heading', { level: 1, name: '1 quiz' })).toBeVisible();
        await expect(page).toHaveURL(new RegExp(`tag=festivals-${id}`));

        await form.getByRole('link', { name: 'Clear filters' }).click();
        await expect(page).toHaveURL(/\/quizzes$/);
        await expect(page.getByRole('heading', { level: 1, name: 'Quizzes' })).toBeVisible();
        await expect(form.getByLabel('Difficulty')).toHaveValue('');

        await page.goBack();
        await expect(page.getByRole('heading', { level: 1, name: '1 quiz' })).toBeVisible();
        await expect(form.getByLabel('Difficulty')).toHaveValue('difficult');
    });

    test('says what found nothing, and shows the results first on a phone', async ({ page }) => {
        await signIn(page, createTestUser('filterphone'), `/quizzes?q=${id}`);
        await page.setViewportSize({ width: 390, height: 844 });
        const form = page.getByRole('main').getByRole('search', { name: 'Filter quizzes' });

        await expect(form).toBeHidden();
        await page.getByRole('button', { name: 'Change filters' }).click();
        await expect(form.getByLabel('Search for')).toBeFocused();
        await form.getByLabel('Search for').fill('nosuchquiz');
        await page.keyboard.press('Enter');

        await expect(page.getByText('Nothing matches “nosuchquiz”. Try removing a filter.')).toBeVisible();
        await expect(form).toBeVisible();

        // Without filters the quizzes come first too.
        await form.getByRole('link', { name: 'Clear filters' }).click();
        await expect(page).toHaveURL(/\/quizzes$/);
        await expect(form).toBeHidden();
        await page.getByRole('button', { name: 'Filter quizzes' }).click();
        await expect(form.getByLabel('Search for')).toBeFocused();
    });
});

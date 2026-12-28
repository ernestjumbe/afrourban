import { expect, test, type Browser, type Page } from '@playwright/test';

import { createTestUser, djangoManage, djangoShell, djangoSkipReason, newProjectContext, signIn, waitForHydration } from './support/django';
import { listingsEnabled, listingsSkipReason } from './support/features';

/** An upcoming event of this test's own, so that seed events stay as they are. */
function createEvent(title: string): number {
    const output = djangoShell(`
from datetime import timedelta
from zoneinfo import ZoneInfo
from django.utils import timezone
from apps.events.models import Event
from apps.users.models import CustomUser

start = (timezone.now() + timedelta(days=30)).replace(hour=18, minute=0, second=0, microsecond=0, tzinfo=ZoneInfo("Europe/London"))
organizer = CustomUser.objects.create_user(email="${title}@example.test".replace(" ", "."), username="${title}".replace(" ", "_").lower()[:30])
event = Event.objects.create(
    owner=organizer, title="${title}", description="Made by a browser test.", category="music",
    start_at=start, end_at=start + timedelta(hours=4), location_type="physical", location_city="Leeds",
    location_state="England", location_country="United Kingdom", location_postcode="LS1 1AA", timezone="Europe/London",
)
print("event", event.pk)
`);
    const id = /event (\d+)/.exec(output)?.[1];
    expect(id, output).toBeTruthy();

    return Number(id);
}

/** Change it as the PATCH endpoint does. `changes` is Python that can use `event`. */
function changeEvent(id: number, changes: string) {
    djangoShell(`
from datetime import timedelta
from apps.events.models import Event
from apps.events.services import event_update

event = Event.objects.get(pk=${id})
event_update(event=event, actor=event.owner, ${changes})
`);
}

function deleteEvent(id: number) {
    djangoShell(`
from apps.events.models import Event

Event.objects.get(pk=${id}).delete()
`);
}

test.describe('with Django', () => {
    test.skip(!djangoManage, djangoSkipReason);
    test.skip(!listingsEnabled, listingsSkipReason);
    test.describe.configure({ timeout: 120_000 });

    const bell = (page: Page) => page.getByRole('link', { name: /^Notifications/ });
    const rows = (page: Page) => page.getByRole('main').getByRole('listitem');

    async function newMember(browser: Browser, label: string, path: string) {
        const page = await (await newProjectContext(browser)).newPage();
        await signIn(page, createTestUser(label), path);

        return page;
    }

    test('a bookmarked event changes, changes again and is removed', async ({ browser }) => {
        const title = `Highlife Night ${Date.now().toString(36)}`;
        const id = createEvent(title);
        const page = await newMember(browser, 'keeper', `/events/${id}`);
        const other = await newMember(browser, 'visitor', `/events/${id}`);

        await page.getByRole('main').getByRole('button', { name: `Bookmark ${title}`, exact: true }).click();
        await expect(page.getByRole('main').getByRole('button', { name: `Bookmarked ${title}. Remove bookmark`, exact: true })).toBeVisible();

        // Two edits give one notification that says both.
        changeEvent(id, 'end_at=event.end_at + timedelta(hours=1)');
        changeEvent(id, 'location={"type": "physical", "city": "Leeds", "state": "England", "country": "United Kingdom", "postcode": "LS1 1AA", "venue": "The Shrine"}');
        await page.goto('/events');
        await expect(bell(page)).toHaveAccessibleName('Notifications, 1 unread');
        await bell(page).click();
        await expect(rows(page)).toHaveCount(1);
        await expect(rows(page)).toContainText(`${title} has changed`);
        await expect(rows(page)).toContainText(/New time: .*18:00 to 23:00 local time.*Before: .*18:00 to 22:00 local time/);
        await expect(rows(page)).toContainText('New place: The Shrine, Leeds, United KingdomBefore: Leeds, United Kingdom');
        await expect(bell(page)).toHaveAccessibleName('Notifications');

        // After it was read, the next change is a new one.
        await rows(page).getByRole('link', { name: `See event ${title}` }).click();
        await expect(page).toHaveURL(new RegExp(`/events/${id}$`));
        changeEvent(id, `title="New ${title}"`);
        await page.goto('/events');
        await expect(bell(page)).toHaveAccessibleName('Notifications, 1 unread');
        await page.goto('/notifications');
        await expect(rows(page)).toHaveCount(2);
        await expect(rows(page).first()).toContainText(`New ${title} has a new nameIt was called ${title}.`);

        // The news about its changes goes with the event.
        deleteEvent(id);
        await page.goto('/notifications');
        await waitForHydration(page);
        await expect(rows(page)).toHaveCount(1);
        await expect(rows(page)).toContainText(`New ${title} is not on AfroUrban any more`);
        await expect(rows(page)).toContainText('It was planned for ');
        await expect(rows(page).getByRole('link')).toHaveCount(0);

        // Somebody without the bookmark is told nothing.
        await other.goto('/notifications');
        await waitForHydration(other);
        await expect(bell(other)).toHaveAccessibleName('Notifications');
        await expect(rows(other)).toHaveCount(0);
    });
});

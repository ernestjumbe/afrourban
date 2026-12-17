# Account deletion screenshots

Captured on 2026-12-13 from the `feature/account-deletion` branch for design review.
Every file is in [`screenshots/`](screenshots/).

- **Desktop** (`d…`): 1440×900 viewport, full page.
- **Mobile** (`m…`): 390×844 viewport at 2× scale, full page.

## How they were made

- **Servers:** Django and `next dev` ran natively against scratch settings:
  - a throwaway SQLite database
  - the file email backend, so the cancel link could be read from the sent email
  - a local-memory cache
- **Driver:** a Playwright script logged in through the real login form and clicked through each flow.
- **Seed accounts** (all with the local test password):
  - Kofi Mensah: owns two organizations, "Lagos Night Kitchen" (5 events, 2 upcoming) and "Accra Sound Collective" (1 upcoming).
  - Ngozi Adeyemi: owns "Brixton Afrobeat Social" (11 events, 3 upcoming).
  - Amara Okafor: a member with two personal events.
  - Zainab Yusuf: staff.
  - Site Admin: the only superuser.

## Things in the images that are not part of the design

- The round **N** badge at the bottom left is the Next.js dev-mode indicator.
- In full-page mobile captures taken after scrolling (`m02`), the sticky header is drawn mid-page.

| Name | Screen | Route | File |
| --- | --- | --- | --- |
| `m01-owner-blocked-mobile` | Owner with one organization, blocked (mobile) | `/settings/account` | [screenshots/m01-owner-blocked-mobile.png](screenshots/m01-owner-blocked-mobile.png) |
| `m02-org-confirm-ready-mobile` | Organization confirmation with matching name typed (mobile) | `/settings/account` | [screenshots/m02-org-confirm-ready-mobile.png](screenshots/m02-org-confirm-ready-mobile.png) |
| `m03-account-form-mobile` | Member can delete: account form, empty (mobile) | `/settings/account` | [screenshots/m03-account-form-mobile.png](screenshots/m03-account-form-mobile.png) |
| `m04-cancel-no-token-mobile` | Cancel page opened without a token (mobile) | `/account-deletion/cancel` | [screenshots/m04-cancel-no-token-mobile.png](screenshots/m04-cancel-no-token-mobile.png) |
| `d01-owner-blocked` | Owner with two organizations, blocked | `/settings/account` | [screenshots/d01-owner-blocked.png](screenshots/d01-owner-blocked.png) |
| `d02-org-confirm-open` | Organization confirmation opened, name empty, button disabled | `/settings/account` | [screenshots/d02-org-confirm-open.png](screenshots/d02-org-confirm-open.png) |
| `d03-org-confirm-partial` | Partial name typed, button still disabled | `/settings/account` | [screenshots/d03-org-confirm-partial.png](screenshots/d03-org-confirm-partial.png) |
| `d04-org-confirm-ready` | Matching name typed (any case), button enabled | `/settings/account` | [screenshots/d04-org-confirm-ready.png](screenshots/d04-org-confirm-ready.png) |
| `d05-after-first-org-deleted` | After deleting one organization, one blocker left | `/settings/account` | [screenshots/d05-after-first-org-deleted.png](screenshots/d05-after-first-org-deleted.png) |
| `d06-account-form-empty` | No blockers left: account form, button disabled | `/settings/account` | [screenshots/d06-account-form-empty.png](screenshots/d06-account-form-empty.png) |
| `d07-account-form-ready` | Password and DELETE filled, button enabled | `/settings/account` | [screenshots/d07-account-form-ready.png](screenshots/d07-account-form-ready.png) |
| `d08-wrong-password` | Wrong password returned from Django onto the field | `/settings/account` | [screenshots/d08-wrong-password.png](screenshots/d08-wrong-password.png) |
| `d09-homepage-notice` | Signed out to the homepage with the scheduled notice | `/?notice=account-deletion-scheduled` | [screenshots/d09-homepage-notice.png](screenshots/d09-homepage-notice.png) |
| `d10-login-while-pending` | Login attempt while deletion is pending | `/login` | [screenshots/d10-login-while-pending.png](screenshots/d10-login-while-pending.png) |
| `d11-cancel-page` | Cancel page opened from the emailed link | `/account-deletion/cancel?token=…` | [screenshots/d11-cancel-page.png](screenshots/d11-cancel-page.png) |
| `d12-cancel-success` | Deletion cancelled | `/account-deletion/cancel?token=…` | [screenshots/d12-cancel-success.png](screenshots/d12-cancel-success.png) |
| `d13-cancel-link-used` | Same link used again: generic invalid message | `/account-deletion/cancel?token=…` | [screenshots/d13-cancel-link-used.png](screenshots/d13-cancel-link-used.png) |
| `d14-cancel-no-token` | Cancel page opened without a token | `/account-deletion/cancel` | [screenshots/d14-cancel-no-token.png](screenshots/d14-cancel-no-token.png) |
| `d15-staff-admin-managed` | Staff account: admin-managed blocker | `/settings/account` | [screenshots/d15-staff-admin-managed.png](screenshots/d15-staff-admin-managed.png) |
| `d16-superuser-blockers` | Only superuser: admin-managed and last-superuser blockers | `/settings/account` | [screenshots/d16-superuser-blockers.png](screenshots/d16-superuser-blockers.png) |

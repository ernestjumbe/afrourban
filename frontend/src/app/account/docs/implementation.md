# Account area implementation

## Routes and Django endpoints

| Route | Reads | Writes (server actions) |
|---|---|---|
| `/account` | — | redirects to `/account/profile` |
| `/account/profile` | `GET /profiles/me/` | `updateProfile` → `PATCH /profiles/me/`; `uploadAvatar` / `removeAvatar` → `POST` / `DELETE /profiles/me/avatar/` |
| `/account/followers` | `GET /members/me/privacy/`, `/members/me/requests/`, and the member's own `followers/` and `following/` | the shared [member actions](../../members/actions.ts) |
| `/account/privacy` | `GET /members/me/privacy/`, `/members/me/blocked/` | `updatePrivacy` → `PATCH /members/me/privacy/`; unblock |
| `/account/events` | `GET /events/bookmarks/?when=upcoming&page=N` and `?when=past&page=N` | the [bookmark actions](../../events/actions.ts): `bookmarkAction` / `removeBookmarkAction` → `POST` / `DELETE /events/{id}/bookmark/` |
| `/account/organizations` | `GET /organizations/?owner_scope=mine&page=N` | — |
| `/account/organizations/new` | `GET /places/?search=` as the owner types | `createOrganization` → `POST /organizations/`, then redirect to the edit page with `?created=1` |
| `/account/organizations/[id]/edit` | `GET /organizations/{id}/`, `GET /places/?search=` | `updateOrganization` → `PATCH`; `uploadLogo` / `removeLogo` → `/logo/` (field `logo`); `uploadCover` / `removeCover` → `/cover/` (field `cover_image`) |
| `/account/settings` | session username | `changeUsername` → `PATCH /auth/username/`; `changePassword` → `POST /auth/password/change/` |

Paths are relative to `API_URL`, which ends in `/api/v1`.

## Behaviour worth knowing

- **Profile 404:** a user without a profile sees "Your profile isn't set up yet" rather than an error page.
- **Date of birth:** set once. When Django has one, the form shows it as text and does not send the field. Without one, the field says that the profile stays private until then; an empty field is not sent. The rules, 13 years included, are in [date-of-birth.ts](../../../lib/date-of-birth.ts).
- **Privacy form:** saved with `onSubmit` and a transition instead of `action`, because React would clear the checkboxes after an action. The private switch is locked under 18, with the reason beside it.
- **Own username:** the followers and privacy pages take it from the privacy endpoint. The session can hold an old one after a change in another browser.
- **Saved events:** each list has its own page number (`upcoming`, `past`), and one can fail while the other shows. The bookmark actions do not call `revalidatePath`, and `BookmarkButton` gets no `refreshes` here, because either would take a removed row away before a wrong press can be undone. When an action also renews the session cookie, Next.js may load the page again and the row goes at once. That is rare and accepted. The page also says that changes are told in the notifications, and links to [`/notifications`](../../notifications/docs/implementation.md).
- **Ownership:** the edit page calls `notFound()` when `owner_id` is not the session user, or on 403/404. Update, upload and remove actions re-fetch the organization and check the owner before mutating.
- **Online-only organizations:** the town and address fields are hidden (not removed) and sent as `null`; physical organizations require both here. The API itself takes an organization without a place.
- **Town field:** `PlacePicker` is an ARIA combobox over the `searchPlaces` server action. It waits 250 ms after typing and ignores late answers. The arrow keys mark a choice, and Enter or Tab takes the marked one. A choice is marked by itself only when it is the only one. Typing again clears `place_id`. `place_label` is only sent back so the text survives an error; it never goes to Django.
- **Missing town:** `needsTown` decides when `TownPrompt` shows, on the organizations list and on the business page. It is off when `place` is missing from the response, as it is from an API release before places.
- **Address and town:** `organizationAddress` adds the saved town as a last line when the address does not name it, so map links work.
- **Form values after errors:** React 19 resets forms after an action, so organization and username actions echo submitted values (`values`) and the profile form uses controlled inputs. Password fields always clear and passwords never appear in returned state.
- **Username cooldown:** Django's `cooldown_active` message is rewritten with a readable UTC date and shown on the `username` field.
- **Images:** `ImageUploadField` validates JPEG/PNG/WebP up to 5 MB in the browser by default (Server Components cannot pass a `validate` function, so leave it unset there); actions validate again with `ImageFileSchema` before calling Django. Plain `<img>` is used for Django media.
- **Media URLs:** Django builds absolute media URLs from the server-to-server request host (in Docker, `http://backend:8000/media/…`). Pages pass every avatar, logo and cover URL through `publicMediaUrl` (`src/lib/api/media.ts`), which turns Django-hosted media into `/media/…`, served by the proxy route `src/app/media/[...path]/route.ts`. Other origins are left unchanged.
- **Select after errors:** React applies a `<select>`'s `defaultValue` only on mount, so the organization type select is keyed by a submission counter and remounts after each action.
- **Username after a change:** the render that follows `changeUsername` still reads the old session cookie, so `UsernameForm` shows the username returned by the action until the next request.

## Tests

- Unit: `frontend/tests/unit/account/{profile,organizations,settings}/` (schemas, actions with `django-client` mocked, form components) and `tests/unit/account/account-nav.test.tsx`.
- End-to-end: `frontend/tests/e2e/account-*.spec.ts`.
